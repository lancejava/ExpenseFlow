from app.core.container import AppContainer


def process_next_extraction_job(container: AppContainer) -> bool:
    return container.document_service.process_next_extraction_job()
