import os
import json

# 多账号管理（从环境变量 ACCOUNTS 读取，JSON 数组格式）
# 例如:
# [
#   {
#     "name": "账号A",
#     "username": "13800000000",
#     "password": "xxx",
#     "feishu_open_id": ""
#   }
# ]

def _load_accounts():
    """从环境变量读取并校验账号 JSON 数组。"""
    raw = os.getenv("ACCOUNTS", "").strip()
    if not raw:
        return []
    try:
        accounts = json.loads(raw)
        if not isinstance(accounts, list):
            raise ValueError("ACCOUNTS 必须是 JSON 数组")
        return accounts
    except json.JSONDecodeError as e:
        raise RuntimeError(f"环境变量 ACCOUNTS 不是合法 JSON: {e}") from e


ACCOUNTS = _load_accounts()

# 当前账号索引（你可以修改）
CURRENT_INDEX = 0
