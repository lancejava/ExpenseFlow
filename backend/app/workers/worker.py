from time import sleep

from app.core.container import AppContainer
from app.workers.queue import process_next_extraction_job


def run_worker(poll_interval_seconds: float = 1.0) -> None:
    container = AppContainer()
    while True:
        processed = process_next_extraction_job(container)
        if not processed:
            sleep(poll_interval_seconds)
