"""Bounded retries for Windows sharing violations (sync clients / virus scanners)."""
import time

def retry_io(operation):
    for attempt in range(7):
        try:
            return operation()
        except OSError as exc:
            if getattr(exc, 'winerror', None) not in (5, 32, 33) or attempt == 6:
                raise
            time.sleep(min(.1 * 2**attempt, 1))
