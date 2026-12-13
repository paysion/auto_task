import tests

import unittest

from utils.feishu_notifier import FeishuNotifier, FeishuNotificationError


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, url, json, timeout):
        self.calls.append({"url": url, "json": json, "timeout": timeout})
        return self.responses.pop(0)


class FeishuNotifierTests(unittest.TestCase):
    def test_send_text_posts_feishu_text_payload(self):
        session = FakeSession([FakeResponse({"code": 0, "msg": "success"})])
        notifier = FeishuNotifier(
            "https://example.invalid/webhook",
            timeout=3,
            session=session,
        )

        result = notifier.send_text("任务执行成功")

        self.assertTrue(result)
        self.assertEqual(session.calls[0]["json"]["msg_type"], "text")
        self.assertEqual(
            session.calls[0]["json"]["content"]["text"],
            "任务执行成功",
        )
        self.assertEqual(session.calls[0]["timeout"], 3)

    def test_send_text_retries_after_feishu_business_error(self):
        session = FakeSession(
            [
                FakeResponse({"code": 19001, "msg": "invalid webhook"}),
                FakeResponse({"code": 0, "msg": "success"}),
            ]
        )
        notifier = FeishuNotifier(
            "https://example.invalid/webhook",
            max_attempts=2,
            retry_delay=0,
            session=session,
        )

        self.assertTrue(notifier.send_text("测试"))
        self.assertEqual(len(session.calls), 2)

    def test_send_text_raises_after_all_attempts_fail(self):
        session = FakeSession(
            [FakeResponse({"code": 19001, "msg": "invalid webhook"})]
        )
        notifier = FeishuNotifier(
            "https://example.invalid/webhook",
            max_attempts=1,
            retry_delay=0,
            session=session,
        )

        with self.assertRaises(FeishuNotificationError):
            notifier.send_text("测试")

    def test_webhook_is_redacted_from_transport_error(self):
        webhook = "https://example.invalid/secret-webhook"

        class FailingSession:
            def post(self, url, json, timeout):
                raise RuntimeError(f"request failed: {url}")

        notifier = FeishuNotifier(
            webhook,
            max_attempts=1,
            retry_delay=0,
            session=FailingSession(),
        )

        with self.assertRaises(FeishuNotificationError) as context:
            notifier.send_text("测试")

        self.assertNotIn(webhook, str(context.exception))
        self.assertIn("<feishu-webhook>", str(context.exception))
    def test_signed_payload_contains_timestamp_and_signature(self):
        session = FakeSession([FakeResponse({"code": 0, "msg": "success"})])
        notifier = FeishuNotifier(
            "https://example.invalid/webhook",
            secret="secret-value",
            session=session,
        )

        notifier.send_text("测试")

        payload = session.calls[0]["json"]
        self.assertIn("timestamp", payload)
        self.assertIn("sign", payload)
        self.assertTrue(payload["sign"])


if __name__ == "__main__":
    unittest.main()
