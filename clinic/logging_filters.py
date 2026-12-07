import logging, re


class RedactCapabilityURLs(logging.Filter):
    def filter(self, record):
        text = record.getMessage()
        text = re.sub(r"/manage/[A-Za-z0-9_-]+/", "/manage/[redacted]/", text)
        text = re.sub(r"/reset/[^/\s]+/[^/\s]+/", "/reset/[redacted]/", text)
        record.msg = text
        record.args = ()
        return True
