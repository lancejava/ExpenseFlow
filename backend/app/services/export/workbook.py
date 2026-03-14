from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import BarChart, DoughnutChart, Reference
from openpyxl.formatting.rule import DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.worksheet import Worksheet

from app.schemas.expenses import ExpenseRecord
from app.services.categorization.catalog import OTHER_CATEGORY_LABEL, SYSTEM_CATEGORIES

OVERVIEW_SHEET = "Monthly Overview"
EXPENSES_SHEET = "Expenses"
LINE_ITEMS_SHEET = "Line Items"
AUDIT_SHEET = "Audit"
USD_CURRENCY_CODE = "USD"

PRIMARY = "FF5B7FFF"
PRIMARY_SOFT = "FFDDE5FF"
SECONDARY = "FFF5F5F7"
BACKGROUND = "FFFAFAFA"
CARD = "FFFFFFFF"
TEXT = "FF1A1A1A"
MUTED = "FF6B7280"
BORDER = "FFE5E7EB"
SUCCESS = "FF10B981"
AMBER = "FFF59E0B"
VIOLET = "FF8B5CF6"
PINK = "FFEC4899"
SKY = "FF38BDF8"
INDIGO = "FF6366F1"
ROSE = "FFFB7185"
RED = "FFEF4444"
SLATE = "FF94A3B8"
STONE = "FFA8A29E"

CATEGORY_HEADER_FILL_BY_LABEL = {
    OTHER_CATEGORY_LABEL: "FFE2E8F0",
    "Shopping": "FFDDE5FF",
    "Meals": "FFFDE7C0",
    "Groceries": "FFD7F5E8",
    "Transport": "FFD7F1FF",
    "Utilities": "FFE0E7FF",
    "Rent": "FFFFE0E6",
    "Office": "FFE7E5E4",
    "Travel": "FFDBEAFE",
    "Entertainment": "FFE9D5FF",
    "Healthcare": "FFFEE2E2",
}

MONEY_NUMBER_FORMAT = '$#,##0.00;[Red]-$#,##0.00;"-"'
DATE_NUMBER_FORMAT = "mmmm d, yyyy"
DATETIME_NUMBER_FORMAT = "mmmm d, yyyy h:mm AM/PM"
DETAIL_HEADER_ROW = 6
DETAIL_DATA_START_ROW = 7


@dataclass(frozen=True)
class RankedMetric:
    label: str
    value: str
    numeric_value: float | None = None


@dataclass(frozen=True)
class OverviewSection:
    currency_code: str
    month_starts: list[date]
    category_labels: list[str]
    monthly_values: dict[date, dict[str, float]]


class ExportWorkbookBuilder:
    """Builds a polished workbook that stays readable while preserving auditability."""

    def build_workbook(self, expenses: list[ExpenseRecord]) -> tuple[bytes, int]:
        workbook = Workbook()
        ordered_expenses = sorted(expenses, key=self._expense_sort_key, reverse=True)

        overview_sheet = workbook.active
        overview_sheet.title = OVERVIEW_SHEET
        self._build_overview_sheet(overview_sheet, ordered_expenses)

        expenses_sheet = workbook.create_sheet(EXPENSES_SHEET)
        self._build_expenses_sheet(expenses_sheet, ordered_expenses)

        line_items_sheet = workbook.create_sheet(LINE_ITEMS_SHEET)
        self._build_line_items_sheet(line_items_sheet, ordered_expenses)

        audit_sheet = workbook.create_sheet(AUDIT_SHEET)
        self._build_audit_sheet(audit_sheet, ordered_expenses)
        audit_sheet.sheet_state = "hidden"

        overview_sheet.sheet_properties.tabColor = PRIMARY
        expenses_sheet.sheet_properties.tabColor = SUCCESS
        line_items_sheet.sheet_properties.tabColor = AMBER
        audit_sheet.sheet_properties.tabColor = MUTED

        for sheet in workbook.worksheets:
            self._autosize(sheet)

        workbook.active = 0
        buffer = BytesIO()
        workbook.save(buffer)
        return buffer.getvalue(), len(expenses)

    def _build_overview_sheet(self, sheet: Worksheet, expenses: list[ExpenseRecord]) -> None:
        sheet.sheet_view.showGridLines = False
        sheet.sheet_view.zoomScale = 90
        category_labels = self._category_labels(expenses)
        table_end_column = max(len(category_labels) + 2, 12)
        total_line_items = sum(len(expense.line_items) for expense in expenses)
        top_block_end_column = max(table_end_column, 14)

        self._merge_and_set(
            sheet,
            start_row=1,
            start_col=1,
            end_row=1,
            end_col=top_block_end_column,
            value="Expense Workbook Overview",
            fill_color=PRIMARY_SOFT,
            font=Font(size=18, bold=True, color=TEXT),
        )
        self._merge_and_set(
            sheet,
            start_row=2,
            start_col=1,
            end_row=2,
            end_col=top_block_end_column,
            value=(
                "Rolling 12-month spending summary with clean detail tabs, "
                "website-aligned styling, and hidden audit references."
            ),
            fill_color=BACKGROUND,
            font=Font(size=10, color=MUTED),
        )

        self._write_metric_cards(sheet, expenses)
        self._write_overview_insights(sheet, expenses)
        self._merge_and_set(
            sheet,
            start_row=15,
            start_col=1,
            end_row=15,
            end_col=top_block_end_column,
            value=(
                f"{total_line_items} line items included across the detail tabs. "
                "Transaction and document identifiers are preserved in the hidden Audit sheet."
            ),
            fill_color=SECONDARY,
            font=Font(size=10, italic=True, color=MUTED),
        )

        sections = self._overview_sections(expenses, category_labels)
        current_row = 17
        for section in sections:
            current_row = self._write_overview_section(
                sheet,
                start_row=current_row,
                section=section,
            )
            current_row += 2

    def _build_expenses_sheet(self, sheet: Worksheet, expenses: list[ExpenseRecord]) -> None:
        sheet.sheet_view.showGridLines = False
        sheet.sheet_view.zoomScale = 90
        headers = [
            "Merchant",
            "Category",
            "Document Date",
            "Saved At",
            "Document Type",
            "Payment Status",
            "Total",
            "Subtotal",
            "Tax",
            "Tip",
            "Currency",
            "Due Date",
            "Recurring Bill",
            "Reimbursement",
            "Tax Related",
            "Notes",
        ]
        self._write_detail_sheet_intro(
            sheet,
            title="Expense Ledger",
            description=(
                "Clean transaction view for budgeting, bookkeeping, and reimbursement review. "
                "Raw identifiers remain in the hidden Audit tab."
            ),
            accent_color=PRIMARY,
            column_count=len(headers),
            summary_items=[
                ("Transactions", str(len(expenses))),
                ("Total spend", self._total_spend_text(expenses)),
                ("Date span", self._date_span_text(expenses)),
                (
                    "Recurring bills",
                    str(sum(1 for expense in expenses if expense.recurring_bill_flag)),
                ),
            ],
        )
        self._write_table_header(
            sheet,
            headers,
            row_index=DETAIL_HEADER_ROW,
            fill_colors=[PRIMARY] * len(headers),
        )

        rows = [
            [
                expense.merchant_name,
                expense.category_label or OTHER_CATEGORY_LABEL,
                self._excel_date(expense.document_date),
                self._excel_datetime(expense.saved_at),
                expense.document_type,
                expense.payment_status,
                self._decimal_money(expense.total),
                self._decimal_money(expense.subtotal),
                self._decimal_money(expense.tax),
                self._decimal_money(expense.tip),
                expense.total.currency_code,
                self._excel_date(expense.due_date),
                self._yes_no(expense.recurring_bill_flag),
                self._yes_no(expense.reimbursement_flag),
                self._yes_no(expense.tax_related_flag),
                expense.notes,
            ]
            for expense in expenses
        ]
        self._write_rows(sheet, start_row=DETAIL_DATA_START_ROW, rows=rows)
        self._add_excel_table(
            sheet,
            display_name="ExpensesTable",
            header_row=DETAIL_HEADER_ROW,
            end_row=DETAIL_HEADER_ROW + len(rows),
            end_col=len(headers),
        )

        self._style_detail_rows(
            sheet,
            data_start_row=DETAIL_DATA_START_ROW,
            money_columns={"G", "H", "I", "J"},
            date_columns={"C", "L"},
            datetime_columns={"D"},
            center_columns={"E", "F", "K", "M", "N", "O"},
        )
        sheet.freeze_panes = f"A{DETAIL_DATA_START_ROW}"

    def _build_line_items_sheet(self, sheet: Worksheet, expenses: list[ExpenseRecord]) -> None:
        sheet.sheet_view.showGridLines = False
        sheet.sheet_view.zoomScale = 90
        headers = [
            "Merchant",
            "Category",
            "Document Date",
            "Description",
            "Quantity",
            "Unit Price",
            "Line Total",
            "Currency",
        ]
        line_item_count = sum(len(expense.line_items) for expense in expenses)
        self._write_detail_sheet_intro(
            sheet,
            title="Line Item Detail",
            description=(
                "Receipt-level itemization for fine-grained review. Empty when a document "
                "does not expose individual line items."
            ),
            accent_color=AMBER,
            column_count=len(headers),
            summary_items=[
                ("Line items", str(line_item_count)),
                ("Documents with items", str(sum(1 for expense in expenses if expense.line_items))),
                ("Date span", self._date_span_text(expenses)),
                ("Currencies", self._currency_list_text(expenses)),
            ],
        )
        self._write_table_header(
            sheet,
            headers,
            row_index=DETAIL_HEADER_ROW,
            fill_colors=[AMBER] * len(headers),
        )

        rows: list[list[object | None]] = []
        for expense in expenses:
            for item in expense.line_items:
                currency_code = (
                    item.line_total.currency_code
                    if item.line_total is not None
                    else expense.total.currency_code
                )
                rows.append(
                    [
                        expense.merchant_name,
                        expense.category_label or OTHER_CATEGORY_LABEL,
                        self._excel_date(expense.document_date),
                        item.description,
                        item.quantity,
                        self._decimal_money(item.unit_price),
                        self._decimal_money(item.line_total),
                        currency_code,
                    ]
                )

        self._write_rows(sheet, start_row=DETAIL_DATA_START_ROW, rows=rows)
        self._add_excel_table(
            sheet,
            display_name="LineItemsTable",
            header_row=DETAIL_HEADER_ROW,
            end_row=DETAIL_HEADER_ROW + len(rows),
            end_col=len(headers),
        )
        self._style_detail_rows(
            sheet,
            data_start_row=DETAIL_DATA_START_ROW,
            money_columns={"F", "G"},
            date_columns={"C"},
            center_columns={"B", "E", "H"},
        )
        sheet.freeze_panes = f"A{DETAIL_DATA_START_ROW}"

    def _build_audit_sheet(self, sheet: Worksheet, expenses: list[ExpenseRecord]) -> None:
        sheet.sheet_view.showGridLines = False
        sheet.sheet_view.zoomScale = 90
        headers = [
            "Expense ID",
            "Document ID",
            "Merchant",
            "Category",
            "Document Date",
            "Saved At",
            "Total",
            "Currency",
        ]
        self._write_detail_sheet_intro(
            sheet,
            title="Audit Reference",
            description=(
                "Internal traceability for support and reconciliation. This tab stays hidden "
                "in normal use so the main workbook remains clean."
            ),
            accent_color=SLATE,
            column_count=len(headers),
            summary_items=[
                ("Audit rows", str(len(expenses))),
                ("Currencies", self._currency_list_text(expenses)),
                ("Date span", self._date_span_text(expenses)),
                ("Visible in app", "Hidden sheet"),
            ],
        )
        self._write_table_header(
            sheet,
            headers,
            row_index=DETAIL_HEADER_ROW,
            fill_colors=[SLATE] * len(headers),
        )

        rows = [
            [
                expense.id,
                expense.document_id,
                expense.merchant_name,
                expense.category_label or OTHER_CATEGORY_LABEL,
                self._excel_date(expense.document_date),
                self._excel_datetime(expense.saved_at),
                self._decimal_money(expense.total),
                expense.total.currency_code,
            ]
            for expense in expenses
        ]
        self._write_rows(sheet, start_row=DETAIL_DATA_START_ROW, rows=rows)
        self._add_excel_table(
            sheet,
            display_name="AuditTable",
            header_row=DETAIL_HEADER_ROW,
            end_row=DETAIL_HEADER_ROW + len(rows),
            end_col=len(headers),
        )

        self._style_detail_rows(
            sheet,
            data_start_row=DETAIL_DATA_START_ROW,
            money_columns={"G"},
            date_columns={"E"},
            datetime_columns={"F"},
            center_columns={"D", "H"},
        )
        sheet.freeze_panes = f"A{DETAIL_DATA_START_ROW}"

    def _write_metric_cards(self, sheet: Worksheet, expenses: list[ExpenseRecord]) -> None:
        currency_codes = sorted(
            {expense.total.currency_code for expense in expenses}
        ) or [USD_CURRENCY_CODE]
        total_minor_by_currency = defaultdict(int)
        category_spend_minor = defaultdict(int)

        for expense in expenses:
            total_minor_by_currency[expense.total.currency_code] += expense.total.amount_minor
            category_spend_minor[expense.category_label or OTHER_CATEGORY_LABEL] += (
                expense.total.amount_minor
            )

        single_currency = len(total_minor_by_currency) == 1
        dominant_currency = currency_codes[0]
        total_expenses = len(expenses)
        top_category = max(
            category_spend_minor.items(),
            key=lambda entry: entry[1],
            default=(OTHER_CATEGORY_LABEL, 0),
        )[0]

        total_spend_value = (
            self._currency_text(total_minor_by_currency[dominant_currency], dominant_currency)
            if single_currency
            else "Mixed currencies"
        )
        average_spend_value = (
            self._currency_text(
                total_minor_by_currency[dominant_currency] // max(total_expenses, 1),
                dominant_currency,
            )
            if single_currency and total_expenses > 0
            else "Per-currency below"
        )

        cards = [
            ("Total spend", total_spend_value, PRIMARY),
            ("Average transaction", average_spend_value, SUCCESS),
            ("Saved expenses", str(total_expenses), VIOLET),
            ("Top category", top_category, AMBER),
        ]
        start_columns = [1, 4, 7, 10]

        for start_col, (title, value, fill_color) in zip(start_columns, cards):
            self._merge_and_set(
                sheet,
                start_row=4,
                start_col=start_col,
                end_row=4,
                end_col=start_col + 2,
                value=title,
                fill_color=fill_color,
                font=Font(size=10, bold=True, color="FFFFFFFF"),
            )
            self._merge_and_set(
                sheet,
                start_row=5,
                start_col=start_col,
                end_row=5,
                end_col=start_col + 2,
                value=value,
                fill_color=CARD,
                font=Font(size=15, bold=True, color=TEXT),
            )

    def _write_overview_insights(self, sheet: Worksheet, expenses: list[ExpenseRecord]) -> None:
        unique_merchants = len(
            {
                expense.merchant_name
                for expense in expenses
                if expense.merchant_name
            }
        )
        recurring_bills = sum(1 for expense in expenses if expense.recurring_bill_flag)
        filed_as_other = sum(
            1
            for expense in expenses
            if not expense.category_label
            or expense.category_label == OTHER_CATEGORY_LABEL
        )
        facts = [
            ("Date span", self._date_span_text(expenses)),
            ("Currencies", self._currency_list_text(expenses)),
            ("Unique merchants", str(unique_merchants)),
            ("Recurring bills", str(recurring_bills)),
            ("Filed as Other", str(filed_as_other)),
        ]

        top_categories = self._ranked_categories(expenses, limit=5)
        top_merchants = self._ranked_merchants(expenses, limit=5)
        status_rows = self._status_rows(expenses)

        self._write_key_value_panel(
            sheet,
            title="Quick facts",
            start_row=8,
            start_col=1,
            rows=facts,
        )
        self._write_ranked_panel(
            sheet,
            title="Top categories",
            start_row=8,
            start_col=5,
            value_header="Spend",
            rows=top_categories,
        )
        self._write_ranked_panel(
            sheet,
            title="Top merchants",
            start_row=8,
            start_col=8,
            value_header="Spend",
            rows=top_merchants,
        )
        self._write_ranked_panel(
            sheet,
            title="Payment status",
            start_row=8,
            start_col=11,
            value_header="Count",
            rows=status_rows,
            numeric_as_currency=False,
        )

    def _write_overview_section(
        self,
        sheet: Worksheet,
        *,
        start_row: int,
        section: OverviewSection,
    ) -> int:
        table_end_col = len(section.category_labels) + 2
        self._merge_and_set(
            sheet,
            start_row=start_row,
            start_col=1,
            end_row=start_row,
            end_col=table_end_col,
            value=f"{section.currency_code} rolling 12-month overview",
            fill_color=SECONDARY,
            font=Font(size=11, bold=True, color=TEXT),
        )

        header_row = start_row + 1
        header_labels = ["Month", *section.category_labels, "Total Spent"]
        fill_colors = [PRIMARY] + [
            CATEGORY_HEADER_FILL_BY_LABEL.get(label, PRIMARY_SOFT)
            for label in section.category_labels
        ] + [PRIMARY]
        self._write_table_header(
            sheet,
            header_labels,
            row_index=header_row,
            fill_colors=fill_colors,
        )

        data_start_row = header_row + 1
        for offset, month_start in enumerate(section.month_starts):
            current_row = data_start_row + offset
            month_values = section.monthly_values[month_start]
            total_value = 0.0

            month_cell = sheet.cell(row=current_row, column=1, value=month_start.replace(day=1))
            month_cell.number_format = "mmmm yyyy"
            month_cell.alignment = Alignment(horizontal="left")

            for column_index, category_label in enumerate(section.category_labels, start=2):
                amount = round(month_values.get(category_label, 0.0), 2)
                total_value += amount
                cell = sheet.cell(row=current_row, column=column_index, value=amount)
                cell.number_format = MONEY_NUMBER_FORMAT

            total_cell = sheet.cell(
                row=current_row,
                column=table_end_col,
                value=round(total_value, 2),
            )
            total_cell.number_format = MONEY_NUMBER_FORMAT

            if offset % 2 == 0:
                self._fill_row(sheet, current_row, 1, table_end_col, BACKGROUND)

        totals_row = data_start_row + len(section.month_starts)
        total_label_cell = sheet.cell(row=totals_row, column=1, value="Total")
        total_label_cell.font = Font(bold=True, color=TEXT)
        for column_index, category_label in enumerate(section.category_labels, start=2):
            total_amount = round(
                sum(
                    section.monthly_values[month_start].get(category_label, 0.0)
                    for month_start in section.month_starts
                ),
                2,
            )
            cell = sheet.cell(row=totals_row, column=column_index, value=total_amount)
            cell.font = Font(bold=True, color=TEXT)
            cell.number_format = MONEY_NUMBER_FORMAT

        overall_total = round(
            sum(
                sum(section.monthly_values[month_start].values())
                for month_start in section.month_starts
            ),
            2,
        )
        total_cell = sheet.cell(row=totals_row, column=table_end_col, value=overall_total)
        total_cell.font = Font(bold=True, color=TEXT)
        total_cell.number_format = MONEY_NUMBER_FORMAT
        self._fill_row(sheet, totals_row, 1, table_end_col, PRIMARY_SOFT)
        self._apply_data_bar(
            sheet,
            start_col=table_end_col,
            start_row=data_start_row,
            end_row=totals_row - 1,
            color=PRIMARY,
        )

        self._add_monthly_spend_chart(
            sheet,
            anchor=f"A{totals_row + 3}",
            title=f"{section.currency_code} monthly spend",
            labels_col=1,
            values_col=table_end_col,
            data_start_row=data_start_row,
            data_end_row=totals_row - 1,
        )
        self._add_category_breakdown_chart(
            sheet,
            anchor=f"{get_column_letter(max(7, table_end_col - 4))}{totals_row + 3}",
            title=f"{section.currency_code} category mix",
            header_row=header_row,
            totals_row=totals_row,
            start_col=2,
            end_col=table_end_col - 1,
        )

        sheet.freeze_panes = f"A{header_row + 1}"
        return totals_row + 18

    def _overview_sections(
        self,
        expenses: list[ExpenseRecord],
        category_labels: list[str],
    ) -> list[OverviewSection]:
        grouped_expenses: dict[str, list[ExpenseRecord]] = defaultdict(list)
        for expense in expenses:
            grouped_expenses[expense.total.currency_code].append(expense)

        if not grouped_expenses:
            grouped_expenses[USD_CURRENCY_CODE] = []

        sections: list[OverviewSection] = []
        for currency_code, currency_expenses in sorted(grouped_expenses.items()):
            anchor_month = self._month_start(
                max(
                    (self._effective_date(expense) for expense in currency_expenses),
                    default=date.today(),
                )
            )
            month_starts = [self._shift_month(anchor_month, offset) for offset in range(-11, 1)]
            monthly_values: dict[date, dict[str, float]] = {
                month_start: {label: 0.0 for label in category_labels}
                for month_start in month_starts
            }

            for expense in currency_expenses:
                month_key = self._month_start(self._effective_date(expense))
                if month_key not in monthly_values:
                    continue
                category_label = expense.category_label or OTHER_CATEGORY_LABEL
                monthly_values[month_key][category_label] = round(
                    monthly_values[month_key].get(category_label, 0.0)
                    + self._decimal_money(expense.total),
                    2,
                )

            sections.append(
                OverviewSection(
                    currency_code=currency_code,
                    month_starts=month_starts,
                    category_labels=category_labels,
                    monthly_values=monthly_values,
                )
            )
        return sections

    def _category_labels(self, expenses: list[ExpenseRecord]) -> list[str]:
        system_labels = [category.label for category in SYSTEM_CATEGORIES]
        extra_labels = sorted(
            {
                expense.category_label
                for expense in expenses
                if expense.category_label and expense.category_label not in system_labels
            }
        )
        return [*system_labels, *extra_labels]

    def _write_table_header(
        self,
        sheet: Worksheet,
        headers: list[str],
        *,
        row_index: int = 1,
        start_col: int = 1,
        fill_colors: list[str] | None = None,
    ) -> None:
        fill_colors = fill_colors or [PRIMARY] * len(headers)
        for column_index, header in enumerate(headers, start=1):
            cell = sheet.cell(
                row=row_index,
                column=start_col + column_index - 1,
                value=header,
            )
            cell.font = Font(
                bold=True,
                color=(
                    "FFFFFFFF"
                    if fill_colors[column_index - 1] == PRIMARY
                    else TEXT
                ),
            )
            cell.fill = PatternFill("solid", fgColor=fill_colors[column_index - 1])
            cell.border = self._border()
            cell.alignment = Alignment(horizontal="center", vertical="center")

    def _write_detail_sheet_intro(
        self,
        sheet: Worksheet,
        *,
        title: str,
        description: str,
        accent_color: str,
        column_count: int,
        summary_items: list[tuple[str, str]],
    ) -> None:
        sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=column_count)
        title_cell = sheet.cell(row=1, column=1, value=title)
        title_cell.font = Font(size=16, bold=True, color=TEXT)
        title_cell.fill = PatternFill("solid", fgColor=PRIMARY_SOFT)
        title_cell.alignment = Alignment(horizontal="left", vertical="center")

        sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=column_count)
        description_cell = sheet.cell(row=2, column=1, value=description)
        description_cell.font = Font(size=10, color=MUTED)
        description_cell.fill = PatternFill("solid", fgColor=BACKGROUND)
        description_cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

        span = max(column_count // len(summary_items), 2)
        for index, (label, value) in enumerate(summary_items):
            start_col = min((index * span) + 1, column_count)
            end_col = (
                column_count
                if index == len(summary_items) - 1
                else min(start_col + span - 1, column_count)
            )
            self._merge_and_set(
                sheet,
                start_row=4,
                start_col=start_col,
                end_row=4,
                end_col=end_col,
                value=f"{label}: {value}",
                fill_color=accent_color,
                font=Font(size=10, bold=True, color="FFFFFFFF"),
            )

    def _write_key_value_panel(
        self,
        sheet: Worksheet,
        *,
        title: str,
        start_row: int,
        start_col: int,
        rows: list[tuple[str, str]],
    ) -> None:
        self._merge_and_set(
            sheet,
            start_row=start_row,
            start_col=start_col,
            end_row=start_row,
            end_col=start_col + 2,
            value=title,
            fill_color=SECONDARY,
            font=Font(size=11, bold=True, color=TEXT),
        )
        self._write_table_header(
            sheet,
            ["Metric", "Value"],
            row_index=start_row + 1,
            start_col=start_col,
            fill_colors=[PRIMARY, PRIMARY],
        )
        for offset, (label, value) in enumerate(rows, start=2):
            row_index = start_row + offset
            label_cell = sheet.cell(row=row_index, column=start_col, value=label)
            label_cell.font = Font(bold=True, color=TEXT)
            label_cell.border = self._border()
            label_cell.fill = PatternFill("solid", fgColor=CARD)
            sheet.merge_cells(
                start_row=row_index,
                start_column=start_col + 1,
                end_row=row_index,
                end_column=start_col + 2,
            )
            value_cell = sheet.cell(row=row_index, column=start_col + 1, value=value)
            value_cell.font = Font(color=TEXT)
            value_cell.border = self._border()
            value_cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            for column_index in range(start_col + 1, start_col + 3):
                sheet.cell(row=row_index, column=column_index).fill = PatternFill(
                    "solid",
                    fgColor=CARD,
                )
                sheet.cell(row=row_index, column=column_index).border = self._border()

    def _write_ranked_panel(
        self,
        sheet: Worksheet,
        *,
        title: str,
        start_row: int,
        start_col: int,
        value_header: str,
        rows: list[RankedMetric],
        numeric_as_currency: bool = True,
    ) -> None:
        self._merge_and_set(
            sheet,
            start_row=start_row,
            start_col=start_col,
            end_row=start_row,
            end_col=start_col + 1,
            value=title,
            fill_color=SECONDARY,
            font=Font(size=11, bold=True, color=TEXT),
        )
        self._write_table_header(
            sheet,
            ["Name", value_header],
            row_index=start_row + 1,
            start_col=start_col,
            fill_colors=[PRIMARY, PRIMARY],
        )

        for offset, item in enumerate(rows, start=2):
            row_index = start_row + offset
            name_cell = sheet.cell(row=row_index, column=start_col, value=item.label)
            name_cell.font = Font(color=TEXT)
            name_cell.fill = PatternFill("solid", fgColor=CARD)
            name_cell.border = self._border()
            value_cell = sheet.cell(row=row_index, column=start_col + 1, value=item.value)
            value_cell.font = Font(color=TEXT)
            value_cell.fill = PatternFill("solid", fgColor=CARD)
            value_cell.border = self._border()
            value_cell.alignment = Alignment(horizontal="right", vertical="center")
            if numeric_as_currency and item.numeric_value is not None:
                value_cell.value = item.numeric_value
                value_cell.number_format = MONEY_NUMBER_FORMAT

        if rows and numeric_as_currency and any(item.numeric_value is not None for item in rows):
            self._apply_data_bar(
                sheet,
                start_col=start_col + 1,
                start_row=start_row + 2,
                end_row=start_row + 1 + len(rows),
                color=SUCCESS,
            )

    def _write_rows(
        self,
        sheet: Worksheet,
        *,
        start_row: int,
        rows: list[list[object | None]],
    ) -> None:
        for row_offset, row_values in enumerate(rows):
            for column_index, value in enumerate(row_values, start=1):
                sheet.cell(row=start_row + row_offset, column=column_index, value=value)

    def _add_excel_table(
        self,
        sheet: Worksheet,
        *,
        display_name: str,
        header_row: int,
        end_row: int,
        end_col: int,
    ) -> None:
        if end_row <= header_row:
            sheet.auto_filter.ref = f"A{header_row}:{get_column_letter(end_col)}{header_row}"
            return
        table = Table(
            displayName=display_name,
            ref=f"A{header_row}:{get_column_letter(end_col)}{end_row}",
        )
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        sheet.add_table(table)

    def _style_detail_rows(
        self,
        sheet: Worksheet,
        *,
        data_start_row: int,
        money_columns: set[str],
        date_columns: set[str] | None = None,
        datetime_columns: set[str] | None = None,
        center_columns: set[str] | None = None,
    ) -> None:
        date_columns = date_columns or set()
        datetime_columns = datetime_columns or set()
        center_columns = center_columns or set()
        max_col = sheet.max_column

        for row_index in range(data_start_row, sheet.max_row + 1):
            if (row_index - data_start_row) % 2 == 0:
                self._fill_row(sheet, row_index, 1, max_col, BACKGROUND)

            for column_index in range(1, max_col + 1):
                cell = sheet.cell(row=row_index, column=column_index)
                column_letter = get_column_letter(column_index)
                cell.border = self._border()
                cell.font = Font(color=TEXT)
                if column_letter in money_columns and cell.value is not None:
                    cell.number_format = MONEY_NUMBER_FORMAT
                elif column_letter in date_columns and cell.value is not None:
                    cell.number_format = DATE_NUMBER_FORMAT
                elif column_letter in datetime_columns and cell.value is not None:
                    cell.number_format = DATETIME_NUMBER_FORMAT

                if column_letter in center_columns:
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

    def _add_monthly_spend_chart(
        self,
        sheet: Worksheet,
        *,
        anchor: str,
        title: str,
        labels_col: int,
        values_col: int,
        data_start_row: int,
        data_end_row: int,
    ) -> None:
        chart = BarChart()
        chart.type = "col"
        chart.title = title
        chart.y_axis.title = "Spend"
        chart.x_axis.title = "Month"
        chart.height = 6.5
        chart.width = 11
        chart.legend = None

        data = Reference(
            sheet,
            min_col=values_col,
            min_row=data_start_row,
            max_row=data_end_row,
        )
        categories = Reference(
            sheet,
            min_col=labels_col,
            min_row=data_start_row,
            max_row=data_end_row,
        )
        chart.add_data(data, titles_from_data=False)
        chart.set_categories(categories)
        chart.series[0].graphicalProperties.solidFill = PRIMARY.replace("FF", "")
        chart.series[0].graphicalProperties.line.solidFill = PRIMARY.replace("FF", "")
        sheet.add_chart(chart, anchor)

    def _add_category_breakdown_chart(
        self,
        sheet: Worksheet,
        *,
        anchor: str,
        title: str,
        header_row: int,
        totals_row: int,
        start_col: int,
        end_col: int,
    ) -> None:
        chart = DoughnutChart()
        chart.title = title
        chart.holeSize = 55
        chart.height = 6.5
        chart.width = 10
        chart.legend.position = "r"

        data = Reference(
            sheet,
            min_col=start_col,
            max_col=end_col,
            min_row=totals_row,
            max_row=totals_row,
        )
        labels = Reference(
            sheet,
            min_col=start_col,
            max_col=end_col,
            min_row=header_row,
            max_row=header_row,
        )
        chart.add_data(data, titles_from_data=False, from_rows=True)
        chart.set_categories(labels)
        sheet.add_chart(chart, anchor)

    def _merge_and_set(
        self,
        sheet: Worksheet,
        *,
        start_row: int,
        start_col: int,
        end_row: int,
        end_col: int,
        value: str,
        fill_color: str,
        font: Font,
    ) -> None:
        sheet.merge_cells(
            start_row=start_row,
            start_column=start_col,
            end_row=end_row,
            end_column=end_col,
        )
        cell = sheet.cell(row=start_row, column=start_col, value=value)
        cell.fill = PatternFill("solid", fgColor=fill_color)
        cell.font = font
        cell.alignment = Alignment(horizontal="left", vertical="center")
        for row in range(start_row, end_row + 1):
            for column in range(start_col, end_col + 1):
                sheet.cell(row=row, column=column).border = self._border()

    def _fill_row(
        self,
        sheet: Worksheet,
        row: int,
        start_col: int,
        end_col: int,
        color: str,
    ) -> None:
        for column in range(start_col, end_col + 1):
            cell = sheet.cell(row=row, column=column)
            cell.fill = PatternFill("solid", fgColor=color)
            cell.border = self._border()

    def _apply_data_bar(
        self,
        sheet: Worksheet,
        *,
        start_col: int,
        start_row: int,
        end_row: int,
        color: str,
    ) -> None:
        if end_row < start_row:
            return
        column_letter = get_column_letter(start_col)
        sheet.conditional_formatting.add(
            f"{column_letter}{start_row}:{column_letter}{end_row}",
            DataBarRule(
                start_type="num",
                start_value=0,
                end_type="max",
                color=color,
                showValue=True,
            ),
        )

    def _autosize(self, sheet: Worksheet) -> None:
        for column_index, column_cells in enumerate(sheet.columns, start=1):
            values = [str(cell.value) for cell in column_cells if cell.value is not None]
            width = max((len(value) for value in values), default=10)
            column_letter = get_column_letter(column_index)
            sheet.column_dimensions[column_letter].width = min(max(width + 2, 12), 26)

    def _expense_sort_key(self, expense: ExpenseRecord) -> tuple[date, datetime]:
        return (self._effective_date(expense), expense.saved_at)

    def _effective_date(self, expense: ExpenseRecord) -> date:
        parsed_date = self._parse_iso_date(expense.document_date)
        return parsed_date or expense.saved_at.date()

    def _month_start(self, value: date) -> date:
        return date(value.year, value.month, 1)

    def _shift_month(self, value: date, delta: int) -> date:
        month_index = (value.year * 12) + value.month - 1 + delta
        year, month = divmod(month_index, 12)
        return date(year, month + 1, 1)

    def _parse_iso_date(self, value: str | None) -> date | None:
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None

    def _excel_date(self, value: str | None) -> date | None:
        return self._parse_iso_date(value)

    def _excel_datetime(self, value: datetime) -> datetime:
        return value.replace(tzinfo=None)

    def _decimal_money(self, value) -> float | None:
        if value is None:
            return None
        return round(value.amount_minor / 100, 2)

    def _currency_text(self, amount_minor: int, currency_code: str) -> str:
        return f"{currency_code} {amount_minor / 100:,.2f}"

    def _total_spend_text(self, expenses: list[ExpenseRecord]) -> str:
        currency_codes = {expense.total.currency_code for expense in expenses}
        if not expenses:
            return f"{USD_CURRENCY_CODE} 0.00"
        if len(currency_codes) != 1:
            return "Mixed currencies"
        currency_code = next(iter(currency_codes))
        total_minor = sum(expense.total.amount_minor for expense in expenses)
        return self._currency_text(total_minor, currency_code)

    def _date_span_text(self, expenses: list[ExpenseRecord]) -> str:
        if not expenses:
            return "No saved dates"
        dates = sorted(self._effective_date(expense) for expense in expenses)
        if dates[0] == dates[-1]:
            return dates[0].strftime("%b %d, %Y")
        return f"{dates[0].strftime('%b %d, %Y')} - {dates[-1].strftime('%b %d, %Y')}"

    def _currency_list_text(self, expenses: list[ExpenseRecord]) -> str:
        currency_codes = sorted({expense.total.currency_code for expense in expenses})
        return ", ".join(currency_codes) if currency_codes else USD_CURRENCY_CODE

    def _ranked_categories(
        self,
        expenses: list[ExpenseRecord],
        *,
        limit: int,
    ) -> list[RankedMetric]:
        totals: dict[str, int] = defaultdict(int)
        counts: dict[str, int] = defaultdict(int)
        currency_codes = {expense.total.currency_code for expense in expenses}
        single_currency = len(currency_codes) == 1
        currency_code = next(iter(currency_codes), USD_CURRENCY_CODE)

        for expense in expenses:
            label = expense.category_label or OTHER_CATEGORY_LABEL
            totals[label] += expense.total.amount_minor
            counts[label] += 1

        ordered = sorted(totals.items(), key=lambda entry: entry[1], reverse=True)[:limit]
        metrics: list[RankedMetric] = []
        for label, amount_minor in ordered:
            if single_currency:
                metrics.append(
                    RankedMetric(
                        label=label,
                        value=self._currency_text(amount_minor, currency_code),
                        numeric_value=amount_minor / 100,
                    )
                )
            else:
                metrics.append(
                    RankedMetric(
                        label=label,
                        value=f"{counts[label]} transactions",
                    )
                )
        return metrics or [RankedMetric(label="No data", value="-")]

    def _ranked_merchants(self, expenses: list[ExpenseRecord], *, limit: int) -> list[RankedMetric]:
        totals: dict[str, int] = defaultdict(int)
        counts: dict[str, int] = defaultdict(int)
        currency_codes = {expense.total.currency_code for expense in expenses}
        single_currency = len(currency_codes) == 1
        currency_code = next(iter(currency_codes), USD_CURRENCY_CODE)

        for expense in expenses:
            merchant_name = expense.merchant_name or "Unknown merchant"
            totals[merchant_name] += expense.total.amount_minor
            counts[merchant_name] += 1

        ordered = sorted(totals.items(), key=lambda entry: entry[1], reverse=True)[:limit]
        metrics: list[RankedMetric] = []
        for merchant_name, amount_minor in ordered:
            if single_currency:
                metrics.append(
                    RankedMetric(
                        label=merchant_name,
                        value=self._currency_text(amount_minor, currency_code),
                        numeric_value=amount_minor / 100,
                    )
                )
            else:
                metrics.append(
                    RankedMetric(
                        label=merchant_name,
                        value=f"{counts[merchant_name]} transactions",
                    )
                )
        return metrics or [RankedMetric(label="No data", value="-")]

    def _status_rows(self, expenses: list[ExpenseRecord]) -> list[RankedMetric]:
        counts: dict[str, int] = defaultdict(int)
        for expense in expenses:
            counts[expense.payment_status or "unknown"] += 1
        ordered = sorted(counts.items(), key=lambda entry: entry[1], reverse=True)
        if not ordered:
            return [RankedMetric(label="No data", value="-")]
        return [
            RankedMetric(label=status.replace("_", " ").title(), value=str(count))
            for status, count in ordered
        ]

    def _yes_no(self, value: bool) -> str:
        return "Yes" if value else "No"

    def _border(self) -> Border:
        side = Side(style="thin", color=BORDER)
        return Border(left=side, right=side, top=side, bottom=side)
