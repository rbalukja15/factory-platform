import logging
import re

# The ingest URL carries the device's token; no log line may keep it.
_TOKEN = re.compile(r"(/api/ingest/hikvision/)[^/\s?'\"]+")


class RedactIngestToken(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if "/api/ingest/" in message:
            record.msg, record.args = _TOKEN.sub(r"\1REDACTED", message), None
        return True
