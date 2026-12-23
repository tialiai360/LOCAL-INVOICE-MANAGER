from __future__ import annotations
import io, csv, shutil, json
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

app=FastAPI(title=APP_NAME,version='0.1.0')
BASE=Path(__file__).resolve().parent.parent
app.mount('/static',StaticFiles(directory=BASE/'static'),name='static')
templates=Jinja2Templates(directory=BASE/'templates')
init_db()

@app.get('/',response_class=HTMLResponse)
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
def api_invoices(q:str='',status:str='',kind:str='',year:str='',page:int=1,limit:int=50):
    where=[]; args=[]
    if q:
        where.append('(seller_name LIKE ? OR seller_tax_id LIKE ? OR invoice_number LIKE ? OR invoice_symbol LIKE ?)'); args += [f'%{q}%']*4
    if status: where.append('payment_status=?'); args.append(status)
    if kind: where.append('invoice_type=?'); args.append(kind)
    if year: where.append('issue_date LIKE ?'); args.append(year+'%')
    sql='SELECT * FROM invoices'+((' WHERE '+' AND '.join(where)) if where else '')
    with connect() as c:
        total=c.execute('SELECT COUNT(*) FROM ('+sql+')',args).fetchone()[0]
        rows=c.execute(sql+' ORDER BY issue_date DESC,id DESC LIMIT ? OFFSET ?',args+[min(max(limit,1),200),(max(page,1)-1)*min(max(limit,1),200)]).fetchall()
    return {'total':total,'page':page,'items':[dict(r) for r in rows]}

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
    name=Path(file.filename).name; data=await file.read(); batch=datetime.now().strftime('%Y%m%d%H%M%S')
    PAYMENT_DIR.mkdir(parents=True,exist_ok=True); dest=PAYMENT_DIR/f'{batch}_{name}'; dest.write_bytes(data)
    records=[]
    if name.lower().endswith('.xlsx'):
        wb=load_workbook(io.BytesIO(data),data_only=True,read_only=True); ws=wb.active
        it=ws.iter_rows(values_only=True); headers=[str(x or '').strip().lower() for x in next(it,[]) ]
        aliases={'seller_tax_id':['mst','mã số thuế','mst người bán'],'seller_name':['nhà cung cấp','tên người bán','tên đơn vị'],'invoice_symbol':['ký hiệu hóa đơn','ký hiệu'],'invoice_number':['số hóa đơn','số hđ'],'invoice_date':['ngày hóa đơn','ngày lập'],'amount':['số tiền thanh toán','tổng thanh toán','số tiền'],'payment_date':['ngày thanh toán'],'reference':['mã giao dịch','số chứng từ'],'description':['nội dung']}
        idx={k:next((headers.index(a) for a in aa if a in headers),None) for k,aa in aliases.items()}
        for row in it:
            def val(k): return row[idx[k]] if idx[k] is not None and idx[k]<len(row) else None
            if val('amount') is None: continue
            records.append({k:val(k) for k in aliases})
        wb.close()
    elif name.lower().endswith('.csv'):
        textdata=data.decode('utf-8-sig'); records=list(csv.DictReader(io.StringIO(textdata)))
    else: raise HTTPException(400,'Hỗ trợ XLSX hoặc CSV')
    count=0
    with connect() as c:
        for r in records:
            def norm(k):
                v=r.get(k); return str(v).strip() if v is not None else None
            amt=money(r.get('amount'))
            if amt is None: continue
            c.execute('INSERT INTO payments(batch_id,payment_date,seller_tax_id,seller_name,invoice_symbol,invoice_number,invoice_date,amount,reference,description,source_file,imported_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(batch,norm('payment_date'),norm('seller_tax_id'),norm('seller_name'),norm('invoice_symbol'),norm('invoice_number'),norm('invoice_date'),amt,norm('reference'),norm('description'),str(dest),datetime.now().isoformat(timespec='seconds'))); count+=1
        # Recalculate matched payment status using exact composite identity; aggregate partial payments.
        c.execute('''UPDATE invoices SET payment_status=CASE WHEN COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.seller_tax_id=invoices.seller_tax_id AND p.invoice_symbol=invoices.invoice_symbol AND p.invoice_number=invoices.invoice_number),0)>=COALESCE(invoices.grand_total,0) AND invoices.grand_total IS NOT NULL THEN 'PAID' WHEN COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.seller_tax_id=invoices.seller_tax_id AND p.invoice_symbol=invoices.invoice_symbol AND p.invoice_number=invoices.invoice_number),0)>0 THEN 'PARTIAL' ELSE 'UNMATCHED' END''')
    log('PAYMENT_IMPORT',f'{name}: {count} rows')
    return {'ok':True,'imported':count,'batch_id':batch}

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

@app.get('/api/health')
def health(): return {'ok':True,'root':str(ROOT),'database':str(db_path()),'time':datetime.now().isoformat(timespec='seconds')}

@app.get('/api/settings')
def settings(): return {'root':str(ROOT),'startup_supported':'Windows startup scripts are provided in scripts/'}
