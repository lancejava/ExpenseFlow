from io import BytesIO

import fitz
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image, ImageDraw

from tests.helpers import register_user


def test_document_review_save_and_export_flow(authenticated_client: TestClient) -> None:
    pdf_bytes = build_sample_pdf(
        """
        Sample Merchant
        Receipt
        Date: 03/13/2026
        Latte 4.50
        Sandwich 12.00
        Subtotal 16.50
        Tax 1.48
        Tip 3.00
        Total 20.98
        """
    )

    upload_response = authenticated_client.post(
        "/documents/upload",
        files={"file": ("corner-cafe-receipt.pdf", pdf_bytes, "application/pdf")},
        data={"source_type": "receipt"},
    )
    assert upload_response.status_code == 201
    document = upload_response.json()
    assert document["status"] == "ready_for_review"
    assert document["preview_url"] == f"/documents/{document['id']}/file"
    assert document["file_url"] == f"/documents/{document['id']}/download"

    preview_response = authenticated_client.get(document["preview_url"])
    assert preview_response.status_code == 200
    assert preview_response.headers["content-disposition"].startswith("inline;")

    download_response = authenticated_client.get(document["file_url"])
    assert download_response.status_code == 200
    assert download_response.headers["content-disposition"].startswith("attachment;")

    documents_response = authenticated_client.get("/documents")
    assert documents_response.status_code == 200
    assert len(documents_response.json()) == 1

    draft_response = authenticated_client.get(f"/documents/{document['id']}/draft")
    assert draft_response.status_code == 200
    draft = draft_response.json()
    assert draft["merchant_name"] == "Sample Merchant"
    assert draft["total"]["amount_minor"] == 2098
    assert draft["document_type"] == "receipt"

    save_response = authenticated_client.post(
        f"/documents/{document['id']}/save",
        json={
            "document_id": document["id"],
            "merchant_name": draft["merchant_name"],
            "document_type": draft["document_type"],
            "document_date": draft["document_date"],
            "subtotal": draft["subtotal"],
            "tax": draft["tax"],
            "tip": draft["tip"],
            "total": draft["total"],
            "payment_status": draft["payment_status"],
            "category_label": "Meals",
            "notes": "Team lunch",
            "line_items": draft["line_items"],
            "reimbursement_flag": True,
            "tax_related_flag": False,
            "recurring_bill_flag": False,
        },
    )
    assert save_response.status_code == 200
    saved_expense = save_response.json()
    assert saved_expense["total"]["amount_minor"] == 2098
    assert saved_expense["reimbursement_flag"] is True

    expenses_response = authenticated_client.get("/expenses")
    assert expenses_response.status_code == 200
    expenses = expenses_response.json()
    assert len(expenses) == 1

    export_response = authenticated_client.post(
        "/exports",
        json={
            "format": "xlsx",
            "export_type": "bookkeeping",
            "filters": {"category_label": "Meals"},
        },
    )
    assert export_response.status_code == 201
    export_job = export_response.json()
    assert export_job["status"] == "completed"
    assert export_job["row_count"] == 1
    assert export_job["download_url"] == f"/exports/{export_job['id']}/download"

    export_detail_response = authenticated_client.get(f"/exports/{export_job['id']}")
    assert export_detail_response.status_code == 200

    export_download_response = authenticated_client.get(export_job["download_url"])
    assert export_download_response.status_code == 200
    assert export_download_response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    workbook = load_workbook(BytesIO(export_download_response.content))
    assert workbook.active.title == "Monthly Overview"
    assert workbook.sheetnames[:4] == [
        "Monthly Overview",
        "Expenses",
        "Line Items",
        "Audit",
    ]

    overview_sheet = workbook["Monthly Overview"]
    assert overview_sheet["A1"].value == "Expense Workbook Overview"
    assert overview_sheet["A8"].value == "Quick facts"
    assert overview_sheet["E8"].value == "Top categories"
    assert len(overview_sheet._charts) == 2

    expenses_sheet = workbook["Expenses"]
    assert expenses_sheet["A1"].value == "Expense Ledger"
    detail_headers = [cell.value for cell in expenses_sheet[6]]
    assert "Expense ID" not in detail_headers
    assert "Document ID" not in detail_headers
    assert detail_headers[:4] == ["Merchant", "Category", "Document Date", "Saved At"]
    assert expenses_sheet["A7"].value == "Sample Merchant"
    assert expenses_sheet["G7"].value == 20.98

    line_items_sheet = workbook["Line Items"]
    assert line_items_sheet["A1"].value == "Line Item Detail"
    assert line_items_sheet["A7"].value == "Sample Merchant"
    assert line_items_sheet["D7"].value == "Latte"

    audit_sheet = workbook["Audit"]
    assert audit_sheet.sheet_state == "hidden"
    assert audit_sheet["A1"].value == "Audit Reference"
    assert audit_sheet["C7"].value == "Sample Merchant"


def test_image_upload_returns_reviewable_document(authenticated_client: TestClient) -> None:
    image_bytes = build_sample_png("SAMPLE UTILITY LLC\nTOTAL 18.99")
    upload_response = authenticated_client.post(
        "/documents/upload",
        files={"file": ("acme-energy.png", image_bytes, "image/png")},
        data={"source_type": "receipt"},
    )

    assert upload_response.status_code == 201
    document = upload_response.json()
    assert document["status"] == "ready_for_review"

    preview_response = authenticated_client.get(document["preview_url"])
    assert preview_response.status_code == 200
    assert preview_response.headers["content-type"].startswith("image/")

    draft_response = authenticated_client.get(f"/documents/{document['id']}/draft")
    assert draft_response.status_code == 200
    draft = draft_response.json()
    assert draft["merchant_name"]


def test_invalid_image_upload_returns_400(authenticated_client: TestClient) -> None:
    upload_response = authenticated_client.post(
        "/documents/upload",
        files={"file": ("broken.png", b"not-a-real-image", "image/png")},
        data={"source_type": "receipt"},
    )

    assert upload_response.status_code == 400
    assert upload_response.json()["detail"] == (
        "Unsupported or unreadable image file. Try PNG, JPG, HEIC, or PDF."
    )


def test_categories_endpoint_returns_system_categories(client: TestClient) -> None:
    response = client.get("/categories")

    assert response.status_code == 200
    categories = response.json()
    assert categories[0]["label"] == "Other"
    assert any(category["label"] == "Shopping" for category in categories)
    assert all(category["is_system"] for category in categories)


def test_review_save_teaches_future_category_hints(authenticated_client: TestClient) -> None:
    first_upload = authenticated_client.post(
        "/documents/upload",
        files={
            "file": (
                "northwind-family-center.pdf",
                build_sample_pdf(
                    """
                    Merchant Sample Center
                    Receipt
                    Total 48.22
                    """
                ),
                "application/pdf",
            )
        },
        data={"source_type": "receipt"},
    )
    assert first_upload.status_code == 201
    first_document = first_upload.json()

    first_draft_response = authenticated_client.get(f"/documents/{first_document['id']}/draft")
    assert first_draft_response.status_code == 200
    first_draft = first_draft_response.json()
    assert first_draft["category_hint"] == "Other"

    save_response = authenticated_client.post(
        f"/documents/{first_document['id']}/save",
        json={
            "document_id": first_document["id"],
            "merchant_name": first_draft["merchant_name"],
            "document_type": first_draft["document_type"],
            "document_date": first_draft["document_date"],
            "subtotal": first_draft["subtotal"],
            "tax": first_draft["tax"],
            "tip": first_draft["tip"],
            "total": first_draft["total"],
            "payment_status": first_draft["payment_status"],
            "category_label": "Shopping",
            "notes": None,
            "line_items": first_draft["line_items"],
            "reimbursement_flag": False,
            "tax_related_flag": False,
            "recurring_bill_flag": False,
        },
    )
    assert save_response.status_code == 200

    second_upload = authenticated_client.post(
        "/documents/upload",
        files={
            "file": (
                "northwind-family-ctr.pdf",
                build_sample_pdf(
                    """
                    Merchant Sample Ctr
                    Receipt
                    Total 12.90
                    """
                ),
                "application/pdf",
            )
        },
        data={"source_type": "receipt"},
    )
    assert second_upload.status_code == 201
    second_document = second_upload.json()

    second_draft_response = authenticated_client.get(f"/documents/{second_document['id']}/draft")
    assert second_draft_response.status_code == 200
    second_draft = second_draft_response.json()
    assert second_draft["category_hint"] == "Shopping"


def test_review_save_teaches_future_merchant_alias_extraction(
    authenticated_client: TestClient,
) -> None:
    first_upload = authenticated_client.post(
        "/documents/upload",
        files={
            "file": (
                "merchant-sample-cntr.pdf",
                build_sample_pdf(
                    """
                    Merchant Sample Cntr
                    Receipt
                    Total 12.80
                    """
                ),
                "application/pdf",
            )
        },
        data={"source_type": "receipt"},
    )
    assert first_upload.status_code == 201
    first_document = first_upload.json()

    first_draft_response = authenticated_client.get(f"/documents/{first_document['id']}/draft")
    assert first_draft_response.status_code == 200
    first_draft = first_draft_response.json()
    assert first_draft["merchant_name"] == "Merchant Sample Cntr"

    save_response = authenticated_client.post(
        f"/documents/{first_document['id']}/save",
        json={
            "document_id": first_document["id"],
            "merchant_name": "Merchant Sample Center",
            "document_type": first_draft["document_type"],
            "document_date": first_draft["document_date"],
            "subtotal": first_draft["subtotal"],
            "tax": first_draft["tax"],
            "tip": first_draft["tip"],
            "total": first_draft["total"],
            "payment_status": first_draft["payment_status"],
            "category_label": "Meals",
            "notes": None,
            "line_items": first_draft["line_items"],
            "reimbursement_flag": False,
            "tax_related_flag": False,
            "recurring_bill_flag": False,
        },
    )
    assert save_response.status_code == 200

    second_upload = authenticated_client.post(
        "/documents/upload",
        files={
            "file": (
                "merchant-sample-cntr-second.pdf",
                build_sample_pdf(
                    """
                    Merchant Sample Cntr
                    Amount Paid 18.20
                    """
                ),
                "application/pdf",
            )
        },
        data={"source_type": "receipt"},
    )
    assert second_upload.status_code == 201
    second_document = second_upload.json()

    second_draft_response = authenticated_client.get(f"/documents/{second_document['id']}/draft")
    assert second_draft_response.status_code == 200
    second_draft = second_draft_response.json()
    assert second_draft["merchant_name"] == "Merchant Sample Center"
    assert second_draft["category_hint"] == "Meals"


def test_review_save_teaches_future_merchant_domain_extraction(
    authenticated_client: TestClient,
) -> None:
    first_upload = authenticated_client.post(
        "/documents/upload",
        files={
            "file": (
                "merchant-domain.pdf",
                build_sample_pdf(
                    """
                    Payment confirmation
                    orders@merchantsamplepay.com
                    Amount Paid 24.50
                    """
                ),
                "application/pdf",
            )
        },
        data={"source_type": "receipt"},
    )
    assert first_upload.status_code == 201
    first_document = first_upload.json()

    first_draft_response = authenticated_client.get(f"/documents/{first_document['id']}/draft")
    assert first_draft_response.status_code == 200
    first_draft = first_draft_response.json()

    save_response = authenticated_client.post(
        f"/documents/{first_document['id']}/save",
        json={
            "document_id": first_document["id"],
            "merchant_name": "Merchant Sample Center",
            "document_type": first_draft["document_type"],
            "document_date": first_draft["document_date"],
            "subtotal": first_draft["subtotal"],
            "tax": first_draft["tax"],
            "tip": first_draft["tip"],
            "total": first_draft["total"],
            "payment_status": first_draft["payment_status"],
            "category_label": "Meals",
            "notes": None,
            "line_items": first_draft["line_items"],
            "reimbursement_flag": False,
            "tax_related_flag": False,
            "recurring_bill_flag": False,
        },
    )
    assert save_response.status_code == 200

    second_upload = authenticated_client.post(
        "/documents/upload",
        files={
            "file": (
                "merchant-domain-second.pdf",
                build_sample_pdf(
                    """
                    Thank you for your order
                    merchantsamplepay.com
                    Amount Paid 18.20
                    """
                ),
                "application/pdf",
            )
        },
        data={"source_type": "receipt"},
    )
    assert second_upload.status_code == 201
    second_document = second_upload.json()

    second_draft_response = authenticated_client.get(f"/documents/{second_document['id']}/draft")
    assert second_draft_response.status_code == 200
    second_draft = second_draft_response.json()
    assert second_draft["merchant_name"] == "Merchant Sample Center"


def test_document_and_expense_routes_require_auth(client: TestClient) -> None:
    upload_response = client.post(
        "/documents/upload",
        files={
            "file": (
                "receipt.pdf",
                build_sample_pdf("Test Receipt\nTotal 12.00"),
                "application/pdf",
            )
        },
        data={"source_type": "receipt"},
    )
    assert upload_response.status_code == 401

    assert client.get("/documents").status_code == 401
    assert client.get("/expenses").status_code == 401
    assert client.post("/exports", json={"format": "xlsx"}).status_code == 401


def test_auth_me_returns_anonymous_session_without_login(client: TestClient) -> None:
    response = client.get("/auth/me")

    assert response.status_code == 200
    assert response.json() == {"user": None, "expires_at": None}


def test_logout_clears_session_and_returns_no_content(client: TestClient) -> None:
    register_user(client, email="logout@example.com", display_name="Logout User")

    logout_response = client.post("/auth/logout")

    assert logout_response.status_code == 204
    assert logout_response.text == ""
    assert client.get("/auth/me").json() == {"user": None, "expires_at": None}


def test_users_only_see_their_own_documents_and_expenses(app) -> None:
    owner_client = TestClient(app)
    second_client = TestClient(app)
    register_user(owner_client, email="owner@example.com", display_name="Owner")
    register_user(second_client, email="second@example.com", display_name="Second")

    upload_response = owner_client.post(
        "/documents/upload",
        files={
            "file": (
                "owner.pdf",
                build_sample_pdf("Owner Shop\nReceipt\nTotal 18.00"),
                "application/pdf",
            )
        },
        data={"source_type": "receipt"},
    )
    assert upload_response.status_code == 201
    owner_document = upload_response.json()

    draft_response = owner_client.get(f"/documents/{owner_document['id']}/draft")
    draft = draft_response.json()
    save_response = owner_client.post(
        f"/documents/{owner_document['id']}/save",
        json={
            "document_id": owner_document["id"],
            "merchant_name": draft["merchant_name"],
            "document_type": draft["document_type"],
            "document_date": draft["document_date"],
            "subtotal": draft["subtotal"],
            "tax": draft["tax"],
            "tip": draft["tip"],
            "total": draft["total"],
            "payment_status": draft["payment_status"],
            "category_label": "Shopping",
            "notes": None,
            "line_items": draft["line_items"],
            "reimbursement_flag": False,
            "tax_related_flag": False,
            "recurring_bill_flag": False,
        },
    )
    assert save_response.status_code == 200

    owner_documents = owner_client.get("/documents").json()
    second_documents = second_client.get("/documents").json()
    owner_expenses = owner_client.get("/expenses").json()
    second_expenses = second_client.get("/expenses").json()

    assert len(owner_documents) == 1
    assert owner_documents[0]["id"] == owner_document["id"]
    assert second_documents == []
    assert len(owner_expenses) == 1
    assert second_expenses == []


def build_sample_pdf(text: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text.strip(), fontsize=12)
    pdf_bytes = document.write()
    document.close()
    return pdf_bytes


def build_sample_png(text: str) -> bytes:
    image = Image.new("RGB", (1200, 600), "white")
    drawer = ImageDraw.Draw(image)
    drawer.text((48, 48), text, fill="black")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
