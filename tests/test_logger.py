import logging
import tempfile
import unittest
from unittest.mock import patch

from utils import logger as logger_module


class LoggerSecurityTests(unittest.TestCase):
    def test_redacts_known_sensitive_values(self):
        text = "账号 13812345678，密码 secret123"

        redacted = logger_module.redact_sensitive_text(
            text,
            {"13812345678", "secret123"},
        )

        self.assertNotIn("13812345678", redacted)
        self.assertNotIn("secret123", redacted)
        self.assertEqual(redacted.count(logger_module._REDACTED), 2)

    def test_sensitive_filter_redacts_formatted_arguments(self):
        sensitive_filter = logger_module.SensitiveDataFilter(
            {"13812345678", "secret123"}
        )
        record = logging.LogRecord(
            name="tests",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="phone=%s password=%s",
            args=("13812345678", "secret123"),
            exc_info=None,
        )

        self.assertTrue(sensitive_filter.filter(record))
        message = record.getMessage()
        self.assertNotIn("13812345678", message)
        self.assertNotIn("secret123", message)

    def test_setup_suppresses_uiautomator2_debug_logs(self):
        root = logging.getLogger()
        uiautomator_logger = logging.getLogger("uiautomator2")
        original_handlers = list(root.handlers)
        original_root_level = root.level
        original_uiautomator_level = uiautomator_logger.level

        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                with patch.object(logger_module, "_configured", False):
                    logger_module.setup_logging(temp_dir)

                self.assertEqual(uiautomator_logger.level, logging.INFO)
            finally:
                for handler in list(root.handlers):
                    if handler not in original_handlers:
                        handler.close()
                        root.removeHandler(handler)
                root.setLevel(original_root_level)
                uiautomator_logger.setLevel(original_uiautomator_level)


if __name__ == "__main__":
    unittest.main()
