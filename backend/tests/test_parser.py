from datetime import date, timedelta

from app.repositories.in_memory import InMemoryRepository
from app.services.categorization.rules import CategorySuggester
from app.services.extraction.merchant_resolver import MerchantNameResolver
from app.services.extraction.parser import ExpenseTextParser
from app.services.extraction.types import ExtractedTextLine


def test_parser_finds_due_date_and_amount_on_following_lines() -> None:
    parser = ExpenseTextParser()
    due_value = date.today() + timedelta(days=30)

    parsed = parser.parse(
        raw_text=f"""
        Sample Power Cooperative
        Billing Statement
        Statement Date 03/01/2026
        Payment Due
        {due_value.strftime("%m/%d/%Y")}
        Amount Due
        126.44
        """,
        original_file_name="sample-power-bill.pdf",
        source_type="pdf",
    )

    assert parsed.document_type == "bill"
    assert parsed.due_date is not None
    assert parsed.due_date.value == due_value.isoformat()
    assert parsed.total is not None
    assert parsed.total.amount_minor == 12644
    assert parsed.payment_status == "pending"


def test_parser_handles_common_ocr_noise_in_payment_keywords() -> None:
    parser = ExpenseTextParser()
    due_value = date.today() + timedelta(days=2)

    parsed = parser.parse(
        raw_text=f"""
        Sample Utility Service
        Bill Statement
        Payrnent Due
        {due_value.strftime("%m/%d/%Y")}
        Arnount Due 89.77
        """,
        original_file_name="sample-utility.pdf",
        source_type="pdf",
    )

    assert parsed.document_type == "bill"
    assert parsed.due_date is not None
    assert parsed.due_date.value == due_value.isoformat()
    assert parsed.total is not None
    assert parsed.total.amount_minor == 8977
    assert parsed.payment_status == "due_soon"


def test_parser_prefers_position_aware_company_resolution() -> None:
    parser = ExpenseTextParser()

    parsed = parser.parse(
        raw_text="""
        123 Main Street
        Springfield, ST 12345
        Billing Statement
        Amount Due 89.77
        """,
        original_file_name="northwind.pdf",
        source_type="pdf",
        text_lines=[
            ExtractedTextLine(
                text="SAMPLE POWER COOPERATIVE LLC",
                page_index=0,
                bbox=(120.0, 32.0, 420.0, 58.0),
                confidence=0.98,
                source="ocr",
            ),
            ExtractedTextLine(
                text="Billing Statement",
                page_index=0,
                bbox=(120.0, 90.0, 360.0, 112.0),
                confidence=0.97,
                source="ocr",
            ),
            ExtractedTextLine(
                text="123 Main Street",
                page_index=0,
                bbox=(120.0, 138.0, 320.0, 160.0),
                confidence=0.97,
                source="ocr",
            ),
        ],
    )

    assert parsed.merchant_name.value == "SAMPLE POWER COOPERATIVE LLC"
    assert parsed.merchant_name.confidence >= 0.85


def test_parser_uses_domain_aligned_candidate_for_receipt() -> None:
    parser = ExpenseTextParser()

    parsed = parser.parse(
        raw_text="""
        112 Example Avenue
        03/13/202606:53PM
        HOME DECOR
        TOTAL
        $30.11
        RETAIL CIRCLE
        billing.retailcircle.example
        """,
        original_file_name="receipt.png",
        source_type="receipt",
    )

    assert parsed.merchant_name.value == "RETAIL CIRCLE"
    assert parsed.document_date is not None
    assert parsed.document_date.value == "2026-03-13"


def test_parser_prefers_explicit_payment_fields_for_email_receipt_screenshot() -> None:
    parser = ExpenseTextParser()

    parsed = parser.parse(
        raw_text="""
        Remit-Online Payment Receipt #1415227_FTLU
        Inbox x
        no-reply@remit-online.com no-reply@remit-online.com via clancysystems.com
        to me
        This is an automated response.
        Thank you for choosing remit-online.com to submit your payment
        for your municipal parking payment.
        Please note your statement will show Sample Parking Desk for this transaction.
        This email is your receipt (#1415227_FTLU).
        Name: Jordan Example
        Card: ############6011
        Merchant: Sample Parking Desk
        Expire: XX/XXXX
        Detail: Civic Parking VA0288413290.00
        $3.95
        Service Fee (non refundable)
        $93.95
        Amount: $93.95
        """,
        original_file_name="Screenshot 2026-03-13 at 10.26.21 PM.png",
        source_type="receipt",
    )

    assert parsed.merchant_name.value == "Sample Parking Desk"
    assert parsed.total is not None
    assert parsed.total.amount_minor == 9395
    assert parsed.payment_status == "paid"


def test_parser_ignores_large_identifier_amounts_when_amount_paid_is_present() -> None:
    parser = ExpenseTextParser()

    parsed = parser.parse(
        raw_text="""
        Payment Receipt
        Descriptor: Sample Service Portal
        Name: Jordan Example
        Detail: Permit TXA9988776655443322.19
        Service Fee 2.50
        Amount Paid: $42.50
        """,
        original_file_name="city-services-email.png",
        source_type="receipt",
    )

    assert parsed.merchant_name.value == "Sample Service Portal"
    assert parsed.total is not None
    assert parsed.total.amount_minor == 4250


def test_parser_prefers_billed_as_field_for_email_receipt_merchants() -> None:
    parser = ExpenseTextParser()

    parsed = parser.parse(
        raw_text="""
        Online payment confirmation
        Inbox
        no-reply@example.com via billinghub.com
        Billed as: Sample Water Utility
        Confirmation #: 11442288
        Transaction Amount: $61.24
        """,
        original_file_name="payment-confirmation.png",
        source_type="receipt",
    )

    assert parsed.merchant_name.value == "Sample Water Utility"
    assert parsed.total is not None
    assert parsed.total.amount_minor == 6124


def test_parser_prefers_property_management_company_for_rent_payment_receipt() -> None:
    parser = ExpenseTextParser()

    parsed = parser.parse(
        raw_text="""
        Dear Jordan Example,
        Thank you for using Sample Pay (A Global Payments Company)!
        RECEIPT DETAILS
        Transaction#:526669990
        ResidentName:JordanExample
        Payment made by: Autopay
        TransactionDate:3-01-26
        Payment amount: $796.00
        Payment Frequency: Monthly
        AuthorizationDate:3-01-26
        Processing Fee: $0.00
        Total: $796.00
        BankAccountending#4522
        PropertyName:1604GroveAveApt2
        PropertyManagement Company:Sample Residential AssociatesLLC
        Thank you for using Sample Pay!
        support.samplepay.com
        """,
        original_file_name="rent-payment-receipt.png",
        source_type="receipt",
    )

    assert parsed.merchant_name.value == "Sample Residential Associates LLC"
    assert parsed.total is not None
    assert parsed.total.amount_minor == 79600
    assert parsed.payment_status == "paid"
    assert parsed.recurring_bill_flag is True


def test_parser_prefers_current_document_semantics_over_learned_profile_history() -> None:
    repository = InMemoryRepository()
    suggester = CategorySuggester(repository=repository)
    suggester.learn(
        user_id="user-1",
        merchant_name="Sample Residential Associates LLC",
        category_label="Rent",
        raw_text="PropertyManagement Company:Sample Residential AssociatesLLC Autopay Monthly",
    )
    parser = ExpenseTextParser(
        merchant_resolver=MerchantNameResolver(repository=repository),
    )

    parsed = parser.parse(
        raw_text="""
        simplepeptide.com
        Your card sale is complete! Below is your receipt with all relevant transaction information.
        Transaction Receipt
        Jan 21, 2026
        7:45:40 PM EST
        $91.29
        Type Card Sale
        Transaction ID 11615958226
        Auth Code 06221D
        Description Simple Peptide - Order 607323
        Order ID 607323
        Billing Details
        Jordan Example
        5 Main Street
        Richmond, VA 23220
        jordan@example.com
        """,
        original_file_name="simple-peptide.png",
        source_type="receipt",
        user_id="user-1",
    )

    assert parsed.merchant_name.value == "Simple Peptide"
    assert parsed.total is not None
    assert parsed.total.amount_minor == 9129


def test_parser_prefers_invoice_header_and_current_zero_total_over_future_charge_language() -> None:
    parser = ExpenseTextParser()

    parsed = parser.parse(
        raw_text="""
        Invoice from LinkedIn Corporation
        Effective Date
        2/17/2026
        Purchaser Email
        lancejavaluyas@gmail.com
        Amount
        $0.00
        Billing Frequency
        Monthly
        Payment Method
        VISA ****3305
        Billed To
        Lance Javaluyas
        Customer Tax ID
        N/A
        Summary
        Premium Career - 1-month free trial
        Subtotal :
        $0.00
        Sales tax : 0%
        $0.00
        Total :
        $0.00
        Payment :
        $0.00
        Balance :
        $0.00
        When your free trial ends on March 17, 2026 you'll pay $39.99
        (plus applicable taxes) each month until you cancel.
        """,
        original_file_name="LNKD_INVOICE_109206444050.pdf",
        source_type="invoice",
    )

    assert parsed.merchant_name.value == "LinkedIn Corporation"
    assert parsed.document_type == "invoice"
    assert parsed.document_date is not None
    assert parsed.document_date.value == "2026-02-17"
    assert parsed.tax is not None
    assert parsed.tax.amount_minor == 0
    assert parsed.total is not None
    assert parsed.total.amount_minor == 0
    assert parsed.payment_status == "pending"
