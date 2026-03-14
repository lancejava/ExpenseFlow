from app.core.config import Settings
from app.db.session import DatabaseSessionManager
from app.integrations.supabase import build_supabase_integration
from app.repositories.sql import SqlRepository
from app.services.auth_service import AuthService
from app.services.categorization.rules import CategorySuggester
from app.services.category_service import CategoryService
from app.services.confidence.scoring import ConfidenceScorer
from app.services.document_service import DocumentService
from app.services.expense_service import ExpenseService
from app.services.export.workbook import ExportWorkbookBuilder
from app.services.export_service import ExportService
from app.services.extraction.merchant_resolver import MerchantNameResolver
from app.services.extraction.parser import ExpenseTextParser
from app.services.extraction.pipeline import ExtractionPipeline
from app.services.extraction.text_extractor import DocumentTextExtractor
from app.services.normalization.expense_normalizer import ExpenseNormalizer
from app.services.ocr.fallback import FallbackOcrService
from app.services.ocr.rapidocr import RapidOcrService
from app.services.ocr.tesseract import TesseractOcrService
from app.services.review_service import ReviewService
from app.storage.local import LocalStorageService
from app.storage.supabase import SupabaseStorageService


class AppContainer:
    def __init__(self) -> None:
        self.settings = Settings()
        self.database = DatabaseSessionManager(
            database_url=self.settings.database_url,
            echo=self.settings.database_echo,
        )
        if self.settings.database_auto_create:
            self.database.ensure_schema()
        self.supabase = build_supabase_integration(self.settings)
        self.storage_service = self._build_storage_service()
        self.repository = SqlRepository(session_factory=self.database.session_factory)
        self.ocr_service = self._build_ocr_service()
        self.auth_service = AuthService(repository=self.repository, settings=self.settings)
        self.category_service = CategoryService()
        self.category_suggester = CategorySuggester(repository=self.repository)
        self.confidence_scorer = ConfidenceScorer()
        self.merchant_resolver = MerchantNameResolver(repository=self.repository)
        self.text_parser = ExpenseTextParser(merchant_resolver=self.merchant_resolver)
        self.text_extractor = DocumentTextExtractor(ocr_service=self.ocr_service)
        self.normalizer = ExpenseNormalizer(
            default_currency_code=self.settings.default_currency_code,
            category_suggester=self.category_suggester
        )
        self.extraction_pipeline = ExtractionPipeline(
            text_extractor=self.text_extractor,
            text_parser=self.text_parser,
            confidence_scorer=self.confidence_scorer,
            category_suggester=self.category_suggester,
            default_currency_code=self.settings.default_currency_code
        )
        self.document_service = DocumentService(
            repository=self.repository,
            storage_service=self.storage_service,
            extraction_pipeline=self.extraction_pipeline
        )
        self.review_service = ReviewService(
            repository=self.repository,
            normalizer=self.normalizer,
            category_suggester=self.category_suggester,
        )
        self.expense_service = ExpenseService(repository=self.repository)
        self.export_service = ExportService(
            repository=self.repository,
            storage_service=self.storage_service,
            workbook_builder=ExportWorkbookBuilder()
        )

    def _build_storage_service(self):
        if self.settings.storage_backend == "supabase":
            return SupabaseStorageService(integration=self.supabase)
        return LocalStorageService(root_path=self.settings.local_storage_path)

    def _build_ocr_service(self):
        if self.settings.ocr_backend == "tesseract":
            return TesseractOcrService()

        return FallbackOcrService(
            primary=RapidOcrService(),
            fallback=TesseractOcrService(),
        )
