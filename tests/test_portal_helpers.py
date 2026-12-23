import pytest

from app.portal import classify_invoice_view_labels, portal_query_plan, split_date_range


def test_split_date_range_keeps_inclusive_boundaries():
    chunks = split_date_range("2026-01-01", "2026-07-15")
    assert chunks == [
        ("2026-01-01", "2026-03-31"),
        ("2026-04-01", "2026-06-30"),
        ("2026-07-01", "2026-07-15"),
    ]


def test_split_date_range_handles_month_end():
    assert split_date_range("2026-01-31", "2026-05-01") == [
        ("2026-01-31", "2026-04-29"),
        ("2026-04-30", "2026-05-01"),
    ]


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2026-02-30", "2026-03-01"),
        ("not-a-date", "2026-03-01"),
        ("2026-04-02", "2026-04-01"),
    ],
)
def test_split_date_range_rejects_invalid_or_reversed_dates(start, end):
    with pytest.raises(ValueError):
        split_date_range(start, end)


def test_split_date_range_rejects_invalid_month_limit():
    with pytest.raises(ValueError):
        split_date_range("2026-01-01", "2026-01-02", max_months=0)


def test_classify_invoice_view_labels():
    result = classify_invoice_view_labels([
        "Hóa đơn điện tử",
        "Hóa đơn có mã khởi tạo từ máy tính tiền",
        "Thông tin khác",
    ])
    assert result["regular_e_invoice_tab"] == "Hóa đơn điện tử"
    assert result["pos_invoice_tab"] == "Hóa đơn có mã khởi tạo từ máy tính tiền"
    assert result["unrecognized"] == ["Thông tin khác"]



def test_portal_query_plan_is_sequential_and_covers_all_categories():
    plan = portal_query_plan("2026-01-01", "2026-07-15")
    assert len(plan) == 3
    assert plan[0]["date_from"] == "2026-01-01"
    assert plan[-1]["date_to"] == "2026-07-15"
    assert all(item["sequential"] is True for item in plan)
    assert all(len(item["categories"]) == 3 for item in plan)
    assert all(item["invoice_views"] == ["regular_e_invoice", "pos_generated_invoice"] for item in plan)
