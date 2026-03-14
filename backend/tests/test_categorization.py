from app.repositories.in_memory import InMemoryRepository
from app.services.categorization.rules import CategorySuggester


def test_category_suggester_classifies_shopping_from_generic_retail_context() -> None:
    suggester = CategorySuggester()

    assert (
        suggester.suggest(
            "General Store Counter",
            raw_text="Order pickup household essentials beauty merchandise",
            document_type="receipt",
        )
        == "Shopping"
    )


def test_category_suggester_classifies_utilities_from_generic_bill_context() -> None:
    suggester = CategorySuggester()

    assert (
        suggester.suggest(
            "Monthly Service Statement",
            raw_text="Account number billing period service address amount due internet fiber",
            document_type="bill",
        )
        == "Utilities"
    )


def test_category_suggester_classifies_meals_from_generic_food_context() -> None:
    suggester = CategorySuggester()

    assert (
        suggester.suggest(
            "Neighborhood Noodle House",
            raw_text="DINE IN TABLE 12 SUBTOTAL 42.75 TAX 3.10 TOTAL 45.85",
            document_type="receipt",
        )
        == "Meals"
    )


def test_category_suggester_uses_ocr_context_clues() -> None:
    suggester = CategorySuggester()

    assert (
        suggester.suggest(
            "Home Decor Counter",
            raw_text="ORDER PICKUP HOUSEHOLD ESSENTIALS MERCHANDISE PERSONAL CARE TOTAL 30.11",
            document_type="receipt",
        )
        == "Shopping"
    )


def test_category_suggester_classifies_unknown_restaurant_name_from_tokens() -> None:
    suggester = CategorySuggester()

    assert (
        suggester.suggest(
            "Neighborhood Noodle House",
            raw_text="DINE IN TABLE 12 SUBTOTAL 42.75 TAX 3.10 TOTAL 45.85",
            document_type="receipt",
        )
        == "Meals"
    )


def test_category_suggester_classifies_transport_from_generic_parking_context() -> None:
    suggester = CategorySuggester()

    assert (
        suggester.suggest(
            "Parking Session Desk",
            raw_text="Merchant: Parking Session Desk\nParking garage trip station Amount: $93.95",
            document_type="receipt",
        )
        == "Transport"
    )


def test_category_suggester_learns_from_reviewed_merchants() -> None:
    repository = InMemoryRepository()
    suggester = CategorySuggester(repository=repository)

    assert (
        suggester.suggest("Merchant Sample Ctr", user_id="user-1", document_type="receipt")
        == "Other"
    )

    suggester.learn(
        user_id="user-1",
        merchant_name="Merchant Sample Center",
        category_label="Shopping",
        raw_text="Visit us at merchantsamplepay.com",
    )

    assert (
        suggester.suggest("Merchant Sample Ctr", user_id="user-1", document_type="receipt")
        == "Shopping"
    )


def test_category_suggester_classifies_rent_from_property_management_context() -> None:
    suggester = CategorySuggester()

    assert (
        suggester.suggest(
            "Sample Residential Associates LLC",
            raw_text=(
                "ResidentName:JordanExample "
                "Payment made by: Autopay "
                "Payment Frequency: Monthly "
                "PropertyManagement Company:Sample Residential AssociatesLLC "
                "Total: $796.00"
            ),
            document_type="receipt",
        )
        == "Rent"
    )


def test_category_suggester_defaults_uncertain_invoice_to_other() -> None:
    suggester = CategorySuggester()

    assert (
        suggester.suggest(
            "Purchaser Email",
            raw_text=(
                "Invoice from LinkedIn Corporation "
                "Billing Frequency Monthly "
                "Premium Career 1-month free trial "
                "Total $0.00 "
                "When your free trial ends you will pay $39.99 each month until you cancel."
            ),
            document_type="invoice",
        )
        == "Other"
    )


def test_category_suggester_does_not_learn_generic_field_labels_as_merchants() -> None:
    repository = InMemoryRepository()
    suggester = CategorySuggester(repository=repository)

    suggester.learn(
        user_id="user-1",
        merchant_name="Purchaser Email",
        category_label="Rent",
        raw_text="Invoice from LinkedIn Corporation Billing Frequency Monthly",
    )

    assert (
        suggester.suggest(
            "Purchaser Email",
            user_id="user-1",
            raw_text="Invoice from LinkedIn Corporation Total $0.00",
            document_type="invoice",
        )
        == "Other"
    )
