from datetime import datetime
from io import BytesIO

from openpyxl import load_workbook

from app.schemas.common import MoneyValue
from app.schemas.documents import DraftLineItem
from app.schemas.expenses import ExpenseRecord
from app.services.export.workbook import ExportWorkbookBuilder


def test_workbook_builder_creates_overview_and_hidden_audit_sheet() -> None:
    builder = ExportWorkbookBuilder()
    workbook_bytes, row_count = builder.build_workbook(
        [
            ExpenseRecord(
                id="expense-1",
                document_id="document-1",
                merchant_name="Northwind Cafe",
                document_type="receipt",
                document_date="2026-01-15",
                total=MoneyValue(amount_minor=2050, currency_code="USD"),
                subtotal=MoneyValue(amount_minor=1800, currency_code="USD"),
                tax=MoneyValue(amount_minor=250, currency_code="USD"),
                category_label="Meals",
                line_items=[
                    DraftLineItem(
                        description="Lunch",
                        quantity=1,
                        unit_price=MoneyValue(amount_minor=2050, currency_code="USD"),
                        line_total=MoneyValue(amount_minor=2050, currency_code="USD"),
                    )
                ],
                saved_at=datetime(2026, 1, 15, 12, 30),
            ),
            ExpenseRecord(
                id="expense-2",
                document_id="document-2",
                merchant_name="Aperture Utilities",
                document_type="bill",
                document_date="2026-02-02",
                total=MoneyValue(amount_minor=7500, currency_code="USD"),
                category_label="Utilities",
                recurring_bill_flag=True,
                line_items=[],
                saved_at=datetime(2026, 2, 2, 8, 0),
            ),
        ]
    )

    assert row_count == 2

    workbook = load_workbook(BytesIO(workbook_bytes))
    assert workbook.sheetnames[:4] == [
        "Monthly Overview",
        "Expenses",
        "Line Items",
        "Audit",
    ]
    assert workbook["Audit"].sheet_state == "hidden"
    assert len(workbook["Monthly Overview"]._charts) == 2
    assert workbook["Monthly Overview"]["A8"].value == "Quick facts"
    assert workbook["Expenses"]["A1"].value == "Expense Ledger"
    assert workbook["Expenses"]["A7"].value == "Aperture Utilities"
    assert workbook["Expenses"]["G7"].value == 75
    assert workbook["Line Items"]["A1"].value == "Line Item Detail"
    assert workbook["Line Items"]["D7"].value == "Lunch"
