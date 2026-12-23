from pathlib import Path
import zipfile
import pytest

def test_zip_path_traversal_rejected_by_ingest(tmp_path, monkeypatch):
    from app import core
    root=tmp_path/'root'
    for name in ['DB_DIR','INVOICE_DIR','PAYMENT_DIR','REPORT_DIR','EXPORT_DIR','BACKUP_DIR','LOG_DIR','CONFIG_DIR']:
        monkeypatch.setattr(core,name,root/name)
    monkeypatch.setattr(core,'ROOT',root)
    # ZIP with a valid XML and an unsafe member; ingest must not write outside extraction root.
    xml=b'<HDon><DLHDon><TTChung><KHMSHDon>1</KHMSHDon><KHHDon>AA</KHHDon><SHDon>1</SHDon><NLap>2026-01-01</NLap></TTChung><NDHDon><NBan><Ten>Test</Ten><MST>123</MST></NBan><NMua><MST>456</MST></NMua></NDHDon></DLHDon></HDon>'
    zpath=tmp_path/'unsafe.zip'
    with zipfile.ZipFile(zpath,'w') as z:
        z.writestr('invoice.xml',xml); z.writestr('../escape.txt','bad')
    core.init_db()
    with pytest.raises(ValueError):
        core.ingest_zip(zpath)
    assert not (tmp_path/'escape.txt').exists()
