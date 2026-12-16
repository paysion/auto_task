"""飞书自定义机器人文本通知。"""
import base64
import hashlib
import hmac
import logging
import time
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger(__name__)


class FeishuNotificationError(RuntimeError):
    """飞书消息发送失败。"""


class FeishuNotifier:
    """封装飞书自定义机器人的签名、重试和脱敏发送逻辑。"""

    def __init__(
        self,
        webhook: str,
        secret: str = "",
        timeout: int = 8,
        max_attempts: int = 3,
        retry_delay: float = 1.0,
        session: Optional[requests.Session] = None,
    ):
        """初始化机器人地址、签名密钥和重试参数。"""
        self.webhook = webhook
        self.secret = secret
        self.timeout = timeout
        self.max_attempts = max(1, max_attempts)
        self.retry_delay = max(0.0, retry_delay)
        self.session = session or requests.Session()

    @staticmethod
    def _signature(timestamp: str, secret: str) -> str:
        """按飞书规则生成时间戳签名。"""
        string_to_sign = f"{timestamp}\n{secret}"
        digest = hmac.new(
            string_to_sign.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
        return base64.b64encode(digest).decode("utf-8")

    def _payload(self, text: str) -> Dict[str, Any]:
        """构造文本消息请求体，配置密钥时附加时间和签名。"""
        payload = {
            "msg_type": "text",
            "content": {"text": text},
        }
        if self.secret:
            timestamp = str(int(time.time()))
            payload["timestamp"] = timestamp
            payload["sign"] = self._signature(timestamp, self.secret)
        return payload

    def _safe_error(self, exc: Exception) -> str:
        """从异常文本中移除 webhook 和签名密钥。"""
        message = str(exc)
        if self.webhook:
            message = message.replace(self.webhook, "<feishu-webhook>")
            token = self.webhook.rstrip("/").rsplit("/", 1)[-1]
            if token:
                message = message.replace(token, "<feishu-webhook>")
        if self.secret:
            message = message.replace(self.secret, "<feishu-secret>")
        return message

    def send_text(self, text: str) -> bool:
        """发送文本消息；失败时重试，最终仍失败则抛出异常。"""
        if not self.webhook:
            raise FeishuNotificationError("未配置飞书 webhook")

        last_error = "未知错误"
        for attempt in range(1, self.max_attempts + 1):
            try:
                response = self.session.post(
                    self.webhook,
                    json=self._payload(text),
                    timeout=self.timeout,
                )
                response.raise_for_status()
                data = response.json()
                code = data.get("code", data.get("StatusCode"))
                if code is not None and int(code) != 0:
                    message = data.get("msg", data.get("StatusMessage", "未知错误"))
                    raise FeishuNotificationError(
                        f"飞书返回错误码 {code}: {message}"
                    )
                return True
            except Exception as exc:
                last_error = self._safe_error(exc)
                if attempt < self.max_attempts:
                    logger.warning(
                        "飞书通知发送失败，第 %s/%s 次：%s",
                        attempt,
                        self.max_attempts,
                        last_error,
                    )
                    if self.retry_delay:
                        time.sleep(self.retry_delay)

        raise FeishuNotificationError(
            f"飞书通知发送失败（已尝试 {self.max_attempts} 次）：{last_error}"
        )
