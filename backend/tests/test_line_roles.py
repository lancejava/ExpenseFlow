from app.services.extraction.line_roles import LineRoleClassifier
from app.services.extraction.types import ExtractedTextLine


def test_line_role_classifier_marks_email_chrome_and_merchant_fields() -> None:
    classifier = LineRoleClassifier()

    lines = classifier.classify(
        [
            ExtractedTextLine(text="Inbox x", page_index=0),
            ExtractedTextLine(
                text="no-reply@remit-online.com via clancysystems.com",
                page_index=0,
            ),
            ExtractedTextLine(text="Merchant: Sample Parking Desk", page_index=0),
            ExtractedTextLine(text="Amount: $93.95", page_index=0),
        ]
    )

    assert lines[0].role == "document_chrome"
    assert lines[1].role in {"contact", "document_chrome"}
    assert lines[2].role == "merchant"
    assert "merchant_field" in lines[2].tags
    assert lines[3].role in {"payment_field", "summary"}
    assert "amount_value" in lines[3].tags


def test_line_role_classifier_marks_total_values_near_summary_labels() -> None:
    classifier = LineRoleClassifier()

    lines = classifier.classify(
        [
            ExtractedTextLine(text="Total", page_index=0),
            ExtractedTextLine(text="$45.82", page_index=0),
        ]
    )

    assert lines[0].role == "summary"
    assert "summary_total" in lines[0].tags
    assert lines[1].role == "summary"
    assert "summary_value" in lines[1].tags


def test_line_role_classifier_distinguishes_recipient_from_biller_fields() -> None:
    classifier = LineRoleClassifier()

    lines = classifier.classify(
        [
            ExtractedTextLine(text="Dear Jordan Example,", page_index=0),
            ExtractedTextLine(text="RECEIPT DETAILS", page_index=0),
            ExtractedTextLine(text="ResidentName:JordanExample", page_index=0),
            ExtractedTextLine(
                text="PropertyManagement Company:Sample Residential AssociatesLLC",
                page_index=0,
            ),
        ]
    )

    assert lines[0].role in {"metadata", "document_chrome"}
    assert "recipient_field" in lines[0].tags
    assert lines[1].role == "header"
    assert "section_header" in lines[1].tags
    assert lines[2].role == "metadata"
    assert "recipient_field" in lines[2].tags
    assert lines[3].role == "merchant"
    assert "merchant_context" in lines[3].tags


def test_line_role_classifier_marks_storefront_domain_as_merchant_signal() -> None:
    classifier = LineRoleClassifier()

    lines = classifier.classify(
        [
            ExtractedTextLine(text="simplepeptide.com", page_index=0),
            ExtractedTextLine(text="Transaction Receipt", page_index=0),
            ExtractedTextLine(text="$91.29", page_index=0),
        ]
    )

    assert lines[0].role == "merchant"
    assert "storefront_domain" in lines[0].tags


def test_line_role_classifier_marks_invoice_header_as_merchant_and_email_label_as_metadata(
) -> None:
    classifier = LineRoleClassifier()

    lines = classifier.classify(
        [
            ExtractedTextLine(text="Invoice from LinkedIn Corporation", page_index=0),
            ExtractedTextLine(text="Purchaser Email", page_index=0),
            ExtractedTextLine(text="lancejavaluyas@gmail.com", page_index=0),
            ExtractedTextLine(text="Effective Date", page_index=0),
        ]
    )

    assert lines[0].role == "merchant"
    assert "document_header" in lines[0].tags
    assert lines[1].role in {"metadata", "contact"}
    assert "metadata_field" in lines[1].tags
    assert lines[2].role in {"contact", "document_chrome"}
    assert lines[3].role == "date"
