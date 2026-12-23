from __future__ import annotations
import io, csv, shutil, json, hashlib
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request
from openpyxl import load_workbook, Workbook
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from .core import *
from .portal import open_portal, portal_status, close_portal, inspect_portal_page, preview_portal_results, navigate_to_incoming_invoices, search_incoming_invoices

app=FastAPI(title=APP_NAME,version='0.1.0')
BASE=Path(__file__).resolve().parent.parent
app.mount('/static',StaticFiles(directory=BASE/'static'),name='static')
templates=Jinja2Templates(directory=BASE/'templates')
init_db()

@app.get('/', response_class=HTMLResponse)
def home(request: Request):
    with connect() as c:
        rows = c.execute(
            'SELECT * FROM invoices ORDER BY issue_date DESC, id DESC LIMIT 100'
        ).fetchall()

        logs = c.execute(
            'SELECT * FROM audit_log ORDER BY id DESC LIMIT 8'
        ).fetchall()

    return templates.TemplateResponse(
        request=request,
        name='index.html',
        context={
            'request': request,
            'stats': invoice_totals(),
            'rows': rows,
            'logs': logs,
            'root': str(ROOT)
        }
    )
@app.get('/api/invoices')
def api_invoices(
    q:str='',
    status:str='',
    kind:str='',
    year:str='',
    date_from:str='',
    date_to:str='',
    page:int=1,
    limit:int=50,
):
    where=[]; args=[]
    if q:
        where.append('(seller_name LIKE ? OR seller_tax_id LIKE ? OR invoice_number LIKE ? OR invoice_symbol LIKE ?)')
        args += [f'%{q}%']*4
    if status:
        where.append('payment_status=?'); args.append(status)
    if kind:
        where.append('invoice_type=?'); args.append(kind)
    if year:
        where.append('issue_date LIKE ?'); args.append(year+'%')
    for label,value in (('Từ ngày',date_from),('Đến ngày',date_to)):
        if value:
            try:
                datetime.strptime(value,'%Y-%m-%d')
            except ValueError:
                raise HTTPException(400,f'{label} không hợp lệ; dùng YYYY-MM-DD')
    if date_from and date_to and date_from>date_to:
        raise HTTPException(400,'Ngày bắt đầu không được lớn hơn ngày kết thúc')
    if date_from:
        where.append('issue_date>=?'); args.append(date_from)
    if date_to:
        where.append('issue_date<=?'); args.append(date_to)
    sql='SELECT * FROM invoices'+((' WHERE '+' AND '.join(where)) if where else '')
    with connect() as c:
        total=c.execute('SELECT COUNT(*) FROM ('+sql+')',args).fetchone()[0]
        safe_limit=min(max(limit,1),200)
        rows=c.execute(
            sql+' ORDER BY issue_date DESC,id DESC LIMIT ? OFFSET ?',
            args+[safe_limit,(max(page,1)-1)*safe_limit],
        ).fetchall()
    return {'total':total,'page':max(page,1),'items':[dict(r) for r in rows]}

@app.post('/api/import/zip')
async def import_zip(file:UploadFile=File(...)):
    if not file.filename.lower().endswith('.zip'): raise HTTPException(400,'Chỉ nhận file ZIP')
    tmp=ROOT/'08_CONFIG'/'incoming'; tmp.mkdir(parents=True,exist_ok=True)
    p=tmp/(datetime.now().strftime('%Y%m%d_%H%M%S_')+Path(file.filename).name)
    p.write_bytes(await file.read())
    try: result=ingest_zip(p)
    except Exception as e: raise HTTPException(400,str(e))
    return {'ok':True,'items':result}

@app.post('/api/import/payments')
async def import_payments(file:UploadFile=File(...)):
    name=Path(file.filename or 'payments.csv').name
    if not name.lower().endswith(('.xlsx','.csv')):
        raise HTTPException(400,'Hỗ trợ XLSX hoặc CSV')
    data=await file.read()
    if not data:
        raise HTTPException(400,'File thanh toán rỗng')
    digest=hashlib.sha256(data).hexdigest()

    with connect() as c:
        previous=c.execute(
            'SELECT batch_id,row_count FROM payment_import_files WHERE sha256=?',
            (digest,),
        ).fetchone()
    if previous:
        return {
            'ok': True,
            'duplicate': True,
            'imported': previous['row_count'],
            'batch_id': previous['batch_id'],
            'message': 'File này đã được nhập trước đó; không nhập trùng.',
        }

    batch=datetime.now().strftime('%Y%m%d%H%M%S%f')
    PAYMENT_DIR.mkdir(parents=True,exist_ok=True)
    dest=PAYMENT_DIR/f'{batch}_{name}'
    dest.write_bytes(data)
    aliases={
        'seller_tax_id':['mst','mã số thuế','mst người bán'],
        'seller_name':['nhà cung cấp','tên người bán','tên đơn vị'],
        'invoice_symbol':['ký hiệu hóa đơn','ký hiệu'],
        'invoice_number':['số hóa đơn','số hđ'],
        'invoice_date':['ngày hóa đơn','ngày lập'],
        'amount':['số tiền thanh toán','tổng thanh toán','số tiền'],
        'payment_date':['ngày thanh toán'],
        'reference':['mã giao dịch','số chứng từ'],
        'description':['nội dung'],
    }
    def canonical_header(value):
        return str(value or '').strip().lower().replace('_',' ').replace('\ufeff','')

    records=[]
    if name.lower().endswith('.xlsx'):
        try:
            wb=load_workbook(io.BytesIO(data),data_only=True,read_only=True)
            ws=wb.active
            iterator=ws.iter_rows(values_only=True)
            headers=[canonical_header(x) for x in next(iterator,[])]
            indexes={key:next((headers.index(canonical_header(alias)) for alias in options if canonical_header(alias) in headers),None) for key,options in aliases.items()}
            for row in iterator:
                record={key:(row[indexes[key]] if indexes[key] is not None and indexes[key]<len(row) else None) for key in aliases}
                if any(value is not None and str(value).strip() for value in record.values()):
                    records.append(record)
            wb.close()
        except Exception as exc:
            raise HTTPException(400,f'Không đọc được file Excel: {exc}')
    else:
        try:
            reader=csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
            header_map={canonical_header(h):h for h in (reader.fieldnames or [])}
            indexes={key:next((header_map[canonical_header(alias)] for alias in options if canonical_header(alias) in header_map),None) for key,options in aliases.items()}
            for row in reader:
                record={key:(row.get(indexes[key]) if indexes[key] else None) for key in aliases}
                if any(value is not None and str(value).strip() for value in record.values()):
                    records.append(record)
        except UnicodeDecodeError:
            raise HTTPException(400,'CSV phải sử dụng UTF-8 hoặc UTF-8 có BOM')

    missing=[key for key in ('seller_tax_id','invoice_symbol','invoice_number','amount') if not any(r.get(key) not in (None,'') for r in records)]
    if missing:
        raise HTTPException(400,'Thiếu cột bắt buộc: MST người bán, ký hiệu hóa đơn, số hóa đơn, số tiền')

    imported=0
    skipped=0
    now=datetime.now().isoformat(timespec='seconds')
    with connect() as c:
        # Recheck inside the transaction to avoid duplicate imports from two requests.
        if c.execute('SELECT 1 FROM payment_import_files WHERE sha256=?',(digest,)).fetchone():
            return {'ok':True,'duplicate':True,'imported':0,'message':'File đã được nhập trước đó.'}
        for record in records:
            def norm(key):
                value=record.get(key)
                return str(value).strip() if value is not None else None
            amount=money(record.get('amount'))
            if not all(norm(key) for key in ('seller_tax_id','invoice_symbol','invoice_number')) or amount is None:
                skipped+=1
                continue
            c.execute(
                'INSERT INTO payments(batch_id,payment_date,seller_tax_id,seller_name,invoice_symbol,invoice_number,invoice_date,amount,reference,description,source_file,imported_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                (batch,norm('payment_date'),norm('seller_tax_id'),norm('seller_name'),norm('invoice_symbol'),norm('invoice_number'),norm('invoice_date'),amount,norm('reference'),norm('description'),str(dest),now),
            )
            imported+=1
        c.execute(
            'INSERT INTO payment_import_files(sha256,batch_id,source_file,imported_at,row_count) VALUES(?,?,?,?,?)',
            (digest,batch,str(dest),now,imported),
        )
        # Amount/date are validation data; matching uses the exact invoice identity.
        c.execute('''UPDATE invoices SET payment_status=
          CASE
            WHEN grand_total IS NOT NULL AND COALESCE((
              SELECT SUM(p.amount) FROM payments p
              WHERE p.seller_tax_id=invoices.seller_tax_id
                AND p.invoice_symbol=invoices.invoice_symbol
                AND p.invoice_number=invoices.invoice_number
            ),0)>=grand_total THEN 'PAID'
            WHEN COALESCE((
              SELECT SUM(p.amount) FROM payments p
              WHERE p.seller_tax_id=invoices.seller_tax_id
                AND p.invoice_symbol=invoices.invoice_symbol
                AND p.invoice_number=invoices.invoice_number
            ),0)>0 THEN 'PARTIAL'
            ELSE 'UNMATCHED'
          END''')
    log('PAYMENT_IMPORT',f'{name}: imported={imported}; skipped={skipped}; SHA256={digest}')
    return {'ok':True,'duplicate':False,'imported':imported,'skipped':skipped,'batch_id':batch}

@app.post('/api/invoices/{invoice_id}/attach/{kind}')
async def attach_file(invoice_id:int, kind:str, file:UploadFile=File(...)):
    if kind not in ('invoice_pdf','verification_pdf'):
        raise HTTPException(400,'Loại tài liệu không hợp lệ')
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(400,'Tài liệu đính kèm phải là PDF')
    with connect() as c: row=c.execute('SELECT * FROM invoices WHERE id=?',(invoice_id,)).fetchone()
    if not row: raise HTTPException(404,'Không tìm thấy hóa đơn')
    if not row['xml_path']: raise HTTPException(400,'Hóa đơn chưa có XML')
    folder=Path(row['xml_path']).parent.parent
    target=folder/('invoice.pdf' if kind=='invoice_pdf' else 'verification.pdf')
    if target.exists(): raise HTTPException(409,'Tài liệu đã tồn tại; không ghi đè bản gốc')
    data=await file.read()
    if not data.startswith(b'%PDF-'): raise HTTPException(400,'File không có cấu trúc PDF hợp lệ')
    target.write_bytes(data)
    with connect() as c: c.execute(f'UPDATE invoices SET {kind}_path=?,updated_at=? WHERE id=?',(str(target),datetime.now().isoformat(timespec='seconds'),invoice_id))
    log('ATTACH_PDF',f'{kind}: {target.name}',invoice_id)
    return {'ok':True,'path':str(target)}

@app.post('/api/invoices/{invoice_id}/package')
def package(invoice_id:int):
    try: return {'ok':True,'path':package_invoice(invoice_id)}
    except Exception as e: raise HTTPException(400,str(e))

@app.post('/api/invoices/{invoice_id}/copy-export')
def copy_export(invoice_id:int):
    with connect() as c: r=c.execute('SELECT * FROM invoices WHERE id=?',(invoice_id,)).fetchone()
    if not r: raise HTTPException(404,'Không tìm thấy hóa đơn')
    src=Path(r['xml_path']).parent.parent.parent/'02_PACKAGED' if r['working_status']=='PACKAGED' and r['xml_path'] else Path(r['xml_path']).parent.parent if r['xml_path'] else None
    if not src or not src.exists(): raise HTTPException(400,'Chưa có hồ sơ để xuất')
    dest=EXPORT_DIR/(datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+src.parent.name); shutil.copytree(src,dest,dirs_exist_ok=False)
    log('COPY_EXPORT',f'Copied to {dest}',invoice_id); return {'ok':True,'path':str(dest)}

@app.get('/api/reports/export.xlsx')
def export_xlsx():
    with connect() as c: rows=c.execute('SELECT seller_tax_id,seller_name,template_no,invoice_symbol,invoice_number,issue_date,subtotal,tax_total,discount_total,fee_total,grand_total,invoice_type,invoice_status,payment_status,working_status FROM invoices ORDER BY issue_date,seller_name').fetchall()
    wb=Workbook(); ws=wb.active; ws.title='Chi tiet hoa don'
    ws.append(['MST người bán','Tên người bán','Ký hiệu mẫu số','Ký hiệu hóa đơn','Số hóa đơn','Ngày lập','Trước thuế','VAT','Chiết khấu','Phí','Tổng thanh toán','Loại','Trạng thái Thuế','Thanh toán','Hồ sơ'])
    for r in rows: ws.append(list(r))
    ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
    for col in ws.columns:
        letter=col[0].column_letter; ws.column_dimensions[letter].width=min(max(max(len(str(x.value or '')) for x in col)+2,12),42)
    out=io.BytesIO(); wb.save(out); out.seek(0)
    return StreamingResponse(out,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename=invoice_report.xlsx'})

@app.post('/api/portal/open')
async def api_portal_open():
    try:
        return await open_portal()
    except Exception as exc:
        raise HTTPException(500,f'Không mở được trình duyệt cổng Thuế: {exc}')


@app.get('/api/portal/status')
async def api_portal_status():
    return await portal_status()


@app.get('/api/portal/inspect')
async def api_portal_inspect():
    try:
        return await inspect_portal_page()
    except Exception as exc:
        raise HTTPException(500,f'Không đọc được cấu trúc trang cổng Thuế: {exc}')


@app.post('/api/portal/navigate-incoming')
async def api_portal_navigate_incoming():
    try:
        return await navigate_to_incoming_invoices()
    except Exception as exc:
        raise HTTPException(500, f"Không mở được mục tra cứu hóa đơn: {exc}")




@app.post('/api/portal/search-incoming')
async def api_portal_search_incoming(date_from:str, date_to:str):
    try:
        return await search_incoming_invoices(date_from, date_to)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(500, f'Không tra cứu được: {exc}')


@app.get('/api/portal/preview-results')
async def api_portal_preview_results():
    try:
        return await preview_portal_results()
    except Exception as exc:
        raise HTTPException(500,f'Không đọc được bảng kết quả cổng Thuế: {exc}')


@app.post('/api/portal/close')
async def api_portal_close():
    return await close_portal()


@app.get('/api/health')
def health(): return {'ok':True,'root':str(ROOT),'database':str(db_path()),'time':datetime.now().isoformat(timespec='seconds')}

@app.get('/api/settings')
def settings(): return {'root':str(ROOT),'startup_supported':'Windows startup scripts are provided in scripts/'}
