from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from app import core


SAMPLE_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<HDon>
  <DLHDon>
    <TTChung>
      <KHMSHDon>1</KHMSHDon>
      <KHHDon>C26TAA</KHHDon>
      <SHDon>0000123</SHDon>
      <NLap>2026-12-22</NLap>
      <DVTTe>VND</DVTTe>
    </TTChung>
    <NDHDon>
      <NBan><Ten>CONG TY TEST</Ten><MST>0312345678</MST></NBan>
      <NMua><MST>1600123456</MST></NMua>
      <TToan>
        <TgTCThue>1000000</TgTCThue>
        <TgTThue>80000.00</TgTThue>
        <TgTTTBSo>1080000</TgTTTBSo>
      </TToan>
    </NDHDon>
  </DLHDon>
</HDon>
"""


@pytest.fixture
def isolated_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "invoice-store"
    monkeypatch.setattr(core, "ROOT", root)
    for name in (
        "DB_DIR", "INVOICE_DIR", "PAYMENT_DIR", "REPORT_DIR",
        "EXPORT_DIR", "BACKUP_DIR", "LOG_DIR", "CONFIG_DIR",
    ):
        monkeypatch.setattr(core, name, root / {
            "DB_DIR": "01_DATABASE",
            "INVOICE_DIR": "02_INVOICES",
            "PAYMENT_DIR": "03_PAYMENT",
            "REPORT_DIR": "04_REPORTS",
            "EXPORT_DIR": "05_EXPORT",
            "BACKUP_DIR": "06_BACKUP",
            "LOG_DIR": "07_LOGS",
            "CONFIG_DIR": "08_CONFIG",
        }[name])
    core.init_db()
    return root


def make_zip(path: Path, xml: bytes = SAMPLE_XML) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("invoice.xml", xml)
        archive.writestr("details.txt", "fixture")
    return path


def test_parse_invoice_xml_extracts_expected_fields() -> None:
    fields = core.parse_invoice_xml(SAMPLE_XML)
    assert fields["seller_tax_id"] == "0312345678"
    assert fields["buyer_tax_id"] == "1600123456"
    assert fields["invoice_number"] == "0000123"
    assert fields["invoice_symbol"] == "C26TAA"
    assert fields["subtotal"] == 1_000_000
    assert fields["tax_total"] == 80_000
    assert fields["grand_total"] == 1_080_000
    assert fields["tax_result"] == "NOT_VERIFIED"


def test_zip_import_is_idempotent_and_preserves_source(
    isolated_store: Path, tmp_path: Path
) -> None:
    archive = make_zip(tmp_path / "invoice.zip")

    first = core.ingest_zip(archive)
    second = core.ingest_zip(archive)

    assert len(first) == len(second) == 1
    assert first[0]["new"] is True
    assert second[0]["new"] is False
    assert core.invoice_totals()["total"] == 1
    assert core.invoice_totals()["xml_count"] == 1

    with core.connect() as db:
        row = db.execute("SELECT * FROM invoices").fetchone()
    assert row["invoice_number"] == "0000123"
    assert Path(row["zip_path"]).read_bytes() == archive.read_bytes()
    assert Path(row["xml_path"]).read_bytes() == SAMPLE_XML


def test_invalid_xml_does_not_create_invoice(
    isolated_store: Path, tmp_path: Path
) -> None:
    archive = make_zip(tmp_path / "invalid.zip", b"<not-closed>")
    with pytest.raises(Exception):
        core.ingest_zip(archive)
    assert core.invoice_totals()["total"] == 0


def test_money_parses_vietnamese_grouping() -> None:
    assert core.money("1.234.567") == 1_234_567
    assert core.money("1.234.567,89") == 1_234_568
    assert core.money(None) is None

def test_zip_rejects_path_traversal_before_import(
    isolated_store: Path, tmp_path: Path
) -> None:
    archive = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("../invoice.xml", SAMPLE_XML)
    with pytest.raises(ValueError, match="Đường dẫn không an toàn"):
        core.ingest_zip(archive)
    assert core.invoice_totals()["total"] == 0


def test_zip_rejects_duplicate_flattened_names(
    isolated_store: Path, tmp_path: Path
) -> None:
    archive = tmp_path / "ambiguous.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("first/invoice.xml", SAMPLE_XML)
        handle.writestr("second/invoice.xml", SAMPLE_XML)
    with pytest.raises(ValueError, match="trùng tên"):
        core.ingest_zip(archive)
    assert core.invoice_totals()["total"] == 0


@pytest.mark.parametrize(("raw", "expected"), [
    (1080000.0, 1_080_000), ("1080000.00", 1_080_000),
    ("1,080,000", 1_080_000), ("1.080.000", 1_080_000),
])
def test_money_does_not_inflate_decimal_amounts(raw, expected) -> None:
    assert core.money(raw) == expected


def test_xml_money_treats_dot_as_decimal_separator() -> None:
    assert core.xml_money("1080000.000000") == 1_080_000
    assert core.xml_money("123.456") == 123
