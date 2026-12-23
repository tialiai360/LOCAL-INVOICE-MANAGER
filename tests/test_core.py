from pathlib import Path
import os, zipfile
from app.core import init_db, ingest_zip, connect, invoice_totals

def test_zip_import_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCAL_INVOICE_ROOT',str(tmp_path/'root'))
    from app import core
    core.ROOT=Path(os.environ['LOCAL_INVOICE_ROOT'])
    core.DB_DIR=core.ROOT/'01_DATABASE'; core.INVOICE_DIR=core.ROOT/'02_INVOICES'
    core.PAYMENT_DIR=core.ROOT/'03_PAYMENT'; core.REPORT_DIR=core.ROOT/'04_REPORTS'; core.EXPORT_DIR=core.ROOT/'05_EXPORT'; core.BACKUP_DIR=core.ROOT/'06_BACKUP'; core.LOG_DIR=core.ROOT/'07_LOGS'; core.CONFIG_DIR=core.ROOT/'08_CONFIG'
    init_db()
    sample=Path(__file__).resolve().parents[2]/'invoice (1).zip'
    if not sample.exists(): return
    first=ingest_zip(sample); second=ingest_zip(sample)
    assert first[0]['new'] is True
    assert second[0]['new'] is False
    assert invoice_totals()['total']==1
