from __future__ import annotations
import os, re, json, hashlib, shutil, sqlite3, zipfile, tempfile, uuid
from pathlib import Path
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from lxml import etree

APP_NAME = 'Local Invoice Manager'
ROOT = Path(os.environ.get('LOCAL_INVOICE_ROOT', r'D:\LOCAL_INVOICE_MANAGER'))
DB_DIR = ROOT / '01_DATABASE'
INVOICE_DIR = ROOT / '02_INVOICES'
PAYMENT_DIR = ROOT / '03_PAYMENT'
REPORT_DIR = ROOT / '04_REPORTS'
EXPORT_DIR = ROOT / '05_EXPORT'
BACKUP_DIR = ROOT / '06_BACKUP'
LOG_DIR = ROOT / '07_LOGS'
CONFIG_DIR = ROOT / '08_CONFIG'


def ensure_dirs():
    for p in [DB_DIR, INVOICE_DIR, PAYMENT_DIR, REPORT_DIR, EXPORT_DIR, BACKUP_DIR, LOG_DIR, CONFIG_DIR]:
        p.mkdir(parents=True, exist_ok=True)


def db_path(): return DB_DIR / 'invoice_manager.sqlite3'

def connect():
    ensure_dirs(); c=sqlite3.connect(db_path(), timeout=30); c.row_factory=sqlite3.Row
    c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA foreign_keys=ON'); return c

SCHEMA = '''
CREATE TABLE IF NOT EXISTS invoices (
 id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_key TEXT NOT NULL UNIQUE,
 seller_tax_id TEXT, seller_name TEXT, buyer_tax_id TEXT, template_no TEXT, invoice_symbol TEXT,
 invoice_number TEXT, issue_date TEXT, currency TEXT DEFAULT 'VND', subtotal INTEGER, tax_total INTEGER,
 discount_total INTEGER, fee_total INTEGER, grand_total INTEGER, tax_result TEXT, invoice_status TEXT,
 invoice_type TEXT, payment_status TEXT DEFAULT 'UNMATCHED', list_source TEXT DEFAULT 'MANUAL',
 first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 xml_path TEXT, zip_path TEXT, invoice_pdf_path TEXT, verification_pdf_path TEXT,
 working_status TEXT DEFAULT 'DISCOVERED', packaged_at TEXT, notes TEXT
);
CREATE INDEX IF NOT EXISTS idx_invoice_date ON invoices(issue_date);
CREATE INDEX IF NOT EXISTS idx_invoice_seller ON invoices(seller_tax_id);
CREATE INDEX IF NOT EXISTS idx_invoice_status ON invoices(payment_status, invoice_status);
CREATE TABLE IF NOT EXISTS invoice_snapshots (
 id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_id INTEGER NOT NULL, observed_at TEXT NOT NULL,
 payload_json TEXT NOT NULL, FOREIGN KEY(invoice_id) REFERENCES invoices(id)
);
CREATE TABLE IF NOT EXISTS payments (
 id INTEGER PRIMARY KEY AUTOINCREMENT, batch_id TEXT NOT NULL, payment_date TEXT,
 seller_tax_id TEXT, seller_name TEXT, invoice_symbol TEXT, invoice_number TEXT,
 invoice_date TEXT, amount INTEGER NOT NULL, reference TEXT, description TEXT, source_file TEXT,
 imported_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_payments_invoice ON payments(seller_tax_id, invoice_symbol, invoice_number);
CREATE TABLE IF NOT EXISTS audit_log (
 id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, action TEXT NOT NULL,
 invoice_id INTEGER, detail TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payment_import_files (
 sha256 TEXT PRIMARY KEY, batch_id TEXT NOT NULL, source_file TEXT NOT NULL,
 imported_at TEXT NOT NULL, row_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
'''

def init_db():
    with connect() as c: c.executescript(SCHEMA)

def log(action, detail, invoice_id=None):
    with connect() as c: c.execute('INSERT INTO audit_log(created_at,action,invoice_id,detail) VALUES(?,?,?,?)',(datetime.now().isoformat(timespec='seconds'),action,invoice_id,str(detail)))

def _to_int(s):
    try: return int(Decimal(s).quantize(Decimal('1')))
    except (InvalidOperation, ValueError): return None

def money(v):
    """Số tiền từ bảng thanh toán (ô số Excel hoặc chuỗi kiểu Việt Nam/quốc tế)."""
    if v is None or str(v).strip()=='': return None
    if isinstance(v,(int,float,Decimal)): return _to_int(str(v))
    s=re.sub(r'[^0-9,.-]','',str(v))
    if re.fullmatch(r'-?\d+\.\d{1,2}',s): return _to_int(s)
    if re.fullmatch(r'-?\d{1,3}(,\d{3}){2,}(\.\d+)?|-?\d{1,3}(,\d{3})+\.\d+',s): return _to_int(s.replace(',',''))
    return _to_int(s.replace('.','').replace(',','.'))

def xml_money(v):
    """Số trong XML hóa đơn: dấu chấm là dấu thập phân, không phân cách hàng nghìn."""
    if v is None: return None
    s=v.strip()
    if re.fullmatch(r'-?\d+(\.\d+)?',s): return _to_int(s)
    return money(s)

def text_at(root, xpath):
    x=root.xpath(xpath)
    if not x: return None
    if isinstance(x[0], str): return x[0].strip() or None
    return (x[0].text or '').strip() or None

def parse_invoice_xml(data: bytes):
    parser=etree.XMLParser(resolve_entities=False,no_network=True,huge_tree=False,recover=False)
    root=etree.fromstring(data, parser)
    # GDT invoice XML commonly uses HDon/DLHDon structure.
    fields={
      'seller_name':text_at(root,'//*[local-name()="NBan"]/*[local-name()="Ten"]'),
      'seller_tax_id':text_at(root,'//*[local-name()="NBan"]/*[local-name()="MST"]'),
      'buyer_tax_id':text_at(root,'//*[local-name()="NMua"]/*[local-name()="MST"]'),
      'template_no':text_at(root,'//*[local-name()="KHMSHDon"]'),
      'invoice_symbol':text_at(root,'//*[local-name()="KHHDon"]'),
      'invoice_number':text_at(root,'//*[local-name()="SHDon"]'),
      'issue_date':text_at(root,'//*[local-name()="NLap"]'),
      'currency':text_at(root,'//*[local-name()="DVTTe"]') or 'VND',
      'subtotal':xml_money(text_at(root,'//*[local-name()="TgTCThue"]')),
      'tax_total':xml_money(text_at(root,'//*[local-name()="TgTThue"]')),
      'discount_total':xml_money(text_at(root,'//*[local-name()="TgTTTBietTru"]') or text_at(root,'//*[local-name()="TgCKTMai"]')),
      'fee_total':xml_money(text_at(root,'//*[local-name()="TgPhi"]')),
      'grand_total':xml_money(text_at(root,'//*[local-name()="TgTTTBSo"]') or text_at(root,'//*[local-name()="TgTTTBietTru"]')),
    }
    # Prefer canonical total field where available; avoid confusing subtotal/tax names.
    if fields['grand_total'] is None:
        fields['grand_total']=xml_money(text_at(root,'//*[local-name()="TgTTTBSo"]'))
    fields['tax_result']='NOT_VERIFIED'
    fields['invoice_type']='E_INVOICE'
    fields['invoice_status']='UNKNOWN'
    fields['payment_status']='UNMATCHED'
    return fields

def invoice_key(f):
    parts=[f.get('seller_tax_id') or '',f.get('template_no') or '',f.get('invoice_symbol') or '',f.get('invoice_number') or '',f.get('issue_date') or '']
    return '|'.join(x.strip() for x in parts)

def safe_name(s): return re.sub(r'[^0-9A-Za-z._-]+','_',str(s or 'UNKNOWN')).strip('_')[:80]

def upsert_invoice(fields, source='MANUAL'):
    now=datetime.now().isoformat(timespec='seconds'); key=invoice_key(fields)
    if not key.strip('|'): raise ValueError('Không đủ trường nhận diện hóa đơn')
    with connect() as c:
        old=c.execute('SELECT * FROM invoices WHERE invoice_key=?',(key,)).fetchone()
        payload=json.dumps(fields,ensure_ascii=False,default=str)
        if old:
            c.execute('INSERT INTO invoice_snapshots(invoice_id,observed_at,payload_json) VALUES(?,?,?)',(old['id'],now,payload))
            # Preserve known file paths and internal payment status; refresh tax/list data.
            cols=['seller_tax_id','seller_name','buyer_tax_id','template_no','invoice_symbol','invoice_number','issue_date','currency','subtotal','tax_total','discount_total','fee_total','grand_total','tax_result','invoice_status','invoice_type']
            vals=[fields.get(k) for k in cols]
            c.execute('UPDATE invoices SET '+','.join(f'{k}=?' for k in cols)+',last_seen_at=?,updated_at=? WHERE id=?',(*vals,now,now,old['id']))
            return old['id'],False
        cols=['invoice_key','seller_tax_id','seller_name','buyer_tax_id','template_no','invoice_symbol','invoice_number','issue_date','currency','subtotal','tax_total','discount_total','fee_total','grand_total','tax_result','invoice_status','invoice_type','payment_status','list_source','first_seen_at','last_seen_at','updated_at']
        vals=[key]+[fields.get(k) for k in cols[1:17]]+[fields.get('payment_status','UNMATCHED'),source,now,now,now]
        cur=c.execute(f"INSERT INTO invoices({','.join(cols)}) VALUES({','.join('?' for _ in cols)})",vals)
        c.execute('INSERT INTO invoice_snapshots(invoice_id,observed_at,payload_json) VALUES(?,?,?)',(cur.lastrowid,now,payload))
        return cur.lastrowid,True

def ingest_zip(zip_path: Path):
    """Import invoice XML files from a ZIP without extracting unsafe or ambiguous paths."""
    ensure_dirs()
    zip_path = Path(zip_path)
    if not zip_path.is_file():
        raise ValueError('Không tìm thấy file ZIP')

    max_members = 500
    max_uncompressed = 100 * 1024 * 1024
    results = []

    with zipfile.ZipFile(zip_path) as archive:
        infos = [info for info in archive.infolist() if not info.is_dir()]
        if not infos:
            raise ValueError('ZIP không chứa dữ liệu')
        if len(infos) > max_members:
            raise ValueError('ZIP có quá nhiều file; vượt giới hạn an toàn')

        total_size = sum(info.file_size for info in infos)
        if total_size > max_uncompressed:
            raise ValueError('Dung lượng giải nén vượt giới hạn 100 MB')

        basenames = [Path(info.filename.replace('\\', '/')).name.casefold() for info in infos]
        if len(basenames) != len(set(basenames)):
            raise ValueError('ZIP có các file trùng tên sau khi giải nén; từ chối để tránh ghi nhầm XML')

        for info in infos:
            normalized = info.filename.replace('\\', '/')
            parts = normalized.split('/')
            if normalized.startswith('/') or any(part in ('..', '') for part in parts):
                raise ValueError(f'Đường dẫn không an toàn trong ZIP: {info.filename}')
            if len(normalized) >= 2 and normalized[1] == ':':
                raise ValueError(f'Đường dẫn ổ đĩa không hợp lệ trong ZIP: {info.filename}')

        xml_infos = [info for info in infos if info.filename.lower().endswith('.xml')]
        if not xml_infos:
            raise ValueError('ZIP không chứa file XML')

        # Validate every XML before creating/updating any invoice record.
        parsed = []
        for info in xml_infos:
            data = archive.read(info)
            fields = parse_invoice_xml(data)
            if not fields.get('seller_tax_id') or not fields.get('invoice_number'):
                raise ValueError(f'XML thiếu trường nhận diện: {info.filename}')
            parsed.append((info, data, fields))

        zip_hash = hashlib.sha256(zip_path.read_bytes()).hexdigest()
        for info, data, fields in parsed:
            iid, is_new = upsert_invoice(fields, 'ZIP_IMPORT')
            folder = (
                INVOICE_DIR
                / (fields.get('issue_date', 'UNKNOWN')[:4] or 'UNKNOWN')
                / (fields.get('issue_date', 'UNKNOWN')[5:7] or 'UNKNOWN')
                / (
                    f"{safe_name(fields.get('seller_tax_id'))}_"
                    f"{safe_name(fields.get('issue_date'))}_"
                    f"{safe_name(fields.get('invoice_symbol'))}_"
                    f"{safe_name(fields.get('invoice_number'))}"
                )
            )
            working = folder / '01_WORKING'
            working.mkdir(parents=True, exist_ok=True)

            # Keep every distinct source ZIP; never silently replace an earlier download.
            source_dir = working / 'source'
            source_dir.mkdir(exist_ok=True)
            zip_dest = source_dir / f'{zip_hash}.zip'
            if not zip_dest.exists():
                shutil.copy2(zip_path, zip_dest)

            extracted = working / 'extracted'
            extracted.mkdir(exist_ok=True)
            for member in infos:
                target = extracted / Path(member.filename.replace('\\', '/')).name
                if not target.exists():
                    target.write_bytes(archive.read(member))

            xml_dest = extracted / Path(info.filename.replace('\\', '/')).name
            with connect() as c:
                c.execute(
                    'UPDATE invoices SET zip_path=?,xml_path=?,working_status=?,updated_at=? WHERE id=?',
                    (
                        str(zip_dest),
                        str(xml_dest),
                        'WORKING',
                        datetime.now().isoformat(timespec='seconds'),
                        iid,
                    ),
                )
            log(
                'ZIP_IMPORT',
                f'Imported {zip_path.name}; XML={info.filename}; SHA256={zip_hash}; new={is_new}',
                iid,
            )
            results.append(
                {'invoice_id': iid, 'new': is_new, 'fields': fields, 'folder': str(folder)}
            )
    return results

def invoice_totals():
    with connect() as c:
        return dict(c.execute('''SELECT COUNT(*) total, COALESCE(SUM(subtotal),0) subtotal,
          COALESCE(SUM(tax_total),0) tax_total, COALESCE(SUM(grand_total),0) grand_total,
          SUM(CASE WHEN xml_path IS NOT NULL THEN 1 ELSE 0 END) xml_count,
          SUM(CASE WHEN payment_status='PAID' THEN 1 ELSE 0 END) paid,
          SUM(CASE WHEN payment_status!='PAID' THEN 1 ELSE 0 END) unpaid FROM invoices''').fetchone())

def package_invoice(invoice_id:int):
    with connect() as c: row=c.execute('SELECT * FROM invoices WHERE id=?',(invoice_id,)).fetchone()
    if not row: raise ValueError('Không tìm thấy hóa đơn')
    if not row['xml_path'] or not Path(row['xml_path']).is_file(): raise ValueError('Thiếu XML')
    if not row['verification_pdf_path'] or not Path(row['verification_pdf_path']).is_file(): raise ValueError('Chưa có PDF trang kiểm tra. Không thể đóng gói hồ sơ hoàn chỉnh.')
    src=Path(row['xml_path']).parent; invoice_folder=src.parent.parent
    final=invoice_folder/'02_PACKAGED'
    if final.exists(): raise ValueError('Bản đóng gói đã tồn tại; không ghi đè. Hãy tạo phiên bản mới.')
    final.mkdir(parents=True)
    files=[]
    for p in [Path(row['zip_path']) if row['zip_path'] else None,Path(row['xml_path']),Path(row['invoice_pdf_path']) if row['invoice_pdf_path'] else None,Path(row['verification_pdf_path']) if row['verification_pdf_path'] else None]:
        if p and p.exists():
            dest=final/(p.name if p.suffix.lower()=='.zip' else ('invoice.pdf' if p.suffix.lower()=='.pdf' and p == Path(row['invoice_pdf_path']) else ('verification.pdf' if p.suffix.lower()=='.pdf' else 'invoice.xml')))
            shutil.copy2(p,dest); files.append(dest)
    # Copy available non-XML assets from extracted folder.
    for p in src.iterdir():
        if p.is_file() and p.suffix.lower() not in ['.xml'] and p.name!='original_download.zip':
            d=final/p.name
            if not d.exists(): shutil.copy2(p,d); files.append(d)
    manifest={'invoice_id':invoice_id,'invoice_key':row['invoice_key'],'packaged_at':datetime.now().isoformat(timespec='seconds'),'files':[{'name':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'size':p.stat().st_size} for p in files], 'verification_pdf_present':bool(row['verification_pdf_path'] and Path(row['verification_pdf_path']).exists()),'invoice_pdf_present':bool(row['invoice_pdf_path'] and Path(row['invoice_pdf_path']).exists())}
    (final/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    with connect() as c: c.execute("UPDATE invoices SET working_status='PACKAGED',packaged_at=?,updated_at=? WHERE id=?",(manifest['packaged_at'],manifest['packaged_at'],invoice_id))
    log('PACKAGE',f'Packaged to {final}',invoice_id)
    return str(final)
