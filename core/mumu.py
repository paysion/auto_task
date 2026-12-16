"""MuMu 模拟器实例的命令行启停与 ADB 就绪检查。"""
from contextlib import contextmanager
import logging
import os
import shutil
import subprocess
import time
from typing import Iterable, Optional, Sequence

import config.settings as settings

logger = logging.getLogger(__name__)

_MAIN_PROCESS_NAME = "MuMuNxMain.exe"
_MAIN_CLOSE_TIMEOUT = 10


class MuMuError(RuntimeError):
    """MuMu 启动、连接或关闭失败。"""


def _creation_flags() -> int:
    """返回隐藏子进程窗口所需的 Windows 创建标志。"""
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _run_command(
    command: Sequence[str],
    timeout: int,
    description: str,
    warn_on_error: bool = True,
) -> Optional[subprocess.CompletedProcess]:
    """执行外部命令，统一处理超时、返回码和输出日志。"""
    logger.debug("[MuMu] %s: %s", description, command)
    try:
        result = subprocess.run(
            list(command),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=_creation_flags(),
        )
    except FileNotFoundError as exc:
        raise MuMuError(f"找不到命令：{command[0]}") from exc
    except subprocess.TimeoutExpired:
        logger.warning("[MuMu] %s 超时（%s 秒）", description, timeout)
        return None
    except OSError as exc:
        raise MuMuError(f"{description}失败：{exc}") from exc

    stdout = (result.stdout or "").strip()
    stderr = (result.stderr or "").strip()
    if result.returncode != 0:
        log_method = logger.warning if warn_on_error else logger.debug
        log_method(
            "[MuMu] %s返回码 %s：%s",
            description,
            result.returncode,
            stderr or stdout or "无输出",
        )
    elif stdout:
        logger.debug("[MuMu] %s输出：%s", description, stdout)
    return result


def _manager_binary() -> str:
    """校验并返回已配置的 MuMuManager 可执行文件路径。"""
    manager_path = settings.MUMU_MANAGER_PATH.strip()
    if not manager_path:
        raise MuMuError("未配置 MUMU_MANAGER_PATH")
    if not os.path.isfile(manager_path):
        raise MuMuError(f"MuMuManager 不存在：{manager_path}")
    return manager_path


def _adb_binary() -> str:
    """解析 ADB 可执行文件路径，支持绝对路径和 PATH 查找。"""
    configured = settings.ADB_EXECUTABLE.strip() or "adb"
    if os.path.isabs(configured) or os.sep in configured or "/" in configured:
        if not os.path.isfile(configured):
            raise MuMuError(f"ADB 不存在：{configured}")
        return configured

    resolved = shutil.which(configured)
    if not resolved:
        raise MuMuError(f"PATH 中找不到 ADB：{configured}")
    return resolved


def _run_manager(
    arguments: Sequence[str],
    description: str,
    timeout: Optional[int] = None,
    warn_on_error: bool = True,
) -> Optional[subprocess.CompletedProcess]:
    """使用 MuMuManager 执行一条管理命令。"""
    return _run_command(
        [_manager_binary(), *arguments],
        timeout=timeout or settings.MUMU_COMMAND_TIMEOUT,
        description=description,
        warn_on_error=warn_on_error,
    )


def _run_adb(
    arguments: Sequence[str],
    description: str,
    timeout: int = 10,
    warn_on_error: bool = True,
) -> Optional[subprocess.CompletedProcess]:
    """使用当前配置的 ADB 执行一条命令。"""
    return _run_command(
        [_adb_binary(), *arguments],
        timeout=timeout,
        description=description,
        warn_on_error=warn_on_error,
    )


def _process_running(image_name: str) -> bool:
    """检查 Windows 进程列表中是否存在指定进程。"""
    result = _run_command(
        ["tasklist", "/FI", f"IMAGENAME eq {image_name}", "/NH"],
        timeout=10,
        description=f"检查进程 {image_name}",
        warn_on_error=False,
    )
    if not result or result.returncode != 0:
        return False
    output = f"{result.stdout or ''}\n{result.stderr or ''}".lower()
    return image_name.lower() in output


def _device_state(device: str) -> str:
    """读取 ADB 设备状态，未连接或查询失败时返回空字符串。"""
    result = _run_adb(
        ["-s", device, "get-state"],
        description=f"检查设备状态 {device}",
        timeout=5,
        warn_on_error=False,
    )
    if not result or result.returncode != 0:
        return ""
    return (result.stdout or "").strip()


def _connect_device(device: str) -> None:
    """设备尚未就绪时尝试执行 ADB connect。"""
    if _device_state(device) == "device":
        return
    result = _run_adb(
        ["connect", device],
        description=f"连接 ADB {device}",
        timeout=10,
        warn_on_error=False,
    )
    if result and result.returncode == 0:
        logger.debug("[MuMu] ADB connect %s：%s", device, result.stdout.strip())


def check_device_ready(device: str, require_boot: bool = True) -> bool:
    """检查 ADB 连接状态，并按需确认 Android 已完成启动。"""
    if _device_state(device) != "device":
        return False
    if not require_boot:
        return True

    result = _run_adb(
        ["-s", device, "shell", "getprop", "sys.boot_completed"],
        description=f"等待 Android 启动 {device}",
        timeout=10,
        warn_on_error=False,
    )
    if not result or result.returncode != 0:
        return False
    return (result.stdout or "").strip() == "1"


def wait_for_ready(
    devices: Optional[Iterable[str]] = None,
    timeout: Optional[int] = None,
    poll_interval: Optional[int] = None,
    connect: bool = True,
    poll_manager: bool = False,
) -> Optional[str]:
    """在候选地址中等待一个 ADB 已连接且 Android 已启动的设备。"""
    addresses = tuple(devices or settings.ADB_DEVICES)
    if not addresses:
        raise MuMuError("没有可用的 ADB 设备地址")

    total_timeout = max(
        0,
        settings.MUMU_INITIAL_READY_TIMEOUT if timeout is None else timeout,
    )
    interval = max(
        1,
        settings.MUMU_POLL_INTERVAL if poll_interval is None else poll_interval,
    )
    deadline = time.monotonic() + total_timeout
    last_log = 0.0
    next_manager_poll = 0.0

    while True:
        now = time.monotonic()
        if poll_manager and now >= next_manager_poll:
            connect_instance_adb()
            next_manager_poll = now + max(10, interval)

        for address in addresses:
            if connect:
                _connect_device(address)
            if check_device_ready(address):
                logger.info("[MuMu] ADB 设备已就绪：%s", address)
                return address

        now = time.monotonic()
        if now >= deadline:
            logger.error(
                "[MuMu] 等待 ADB 设备超时（%s 秒）：%s",
                total_timeout,
                ", ".join(addresses),
            )
            return None
        if now - last_log >= 30:
            logger.info(
                "[MuMu] 等待 ADB 设备就绪：%s",
                ", ".join(addresses),
            )
            last_log = now
        time.sleep(min(interval, max(0.0, deadline - now)))


def launch_instance() -> Optional[subprocess.CompletedProcess]:
    """启动配置的 MuMu 实例；已运行时由 MuMuManager 按幂等方式处理。"""
    logger.info(
        "[MuMu] 启动实例 %s",
        settings.MUMU_INSTANCE_INDEX,
    )
    return _run_manager(
        ["control", "-v", str(settings.MUMU_INSTANCE_INDEX), "launch"],
        description="启动 MuMu 实例",
    )


def connect_instance_adb() -> Optional[subprocess.CompletedProcess]:
    """让 MuMuManager 连接其当前实例对应的 ADB 端口。"""
    return _run_manager(
        ["adb", "-v", str(settings.MUMU_INSTANCE_INDEX)],
        description="连接 MuMu 实例 ADB",
        timeout=15,
        warn_on_error=False,
    )


def shutdown_instance() -> bool:
    """关闭配置的 MuMu 实例，并等待 ADB 设备消失。"""
    logger.info(
        "[MuMu] 关闭实例 %s",
        settings.MUMU_INSTANCE_INDEX,
    )
    _run_manager(
        ["control", "-v", str(settings.MUMU_INSTANCE_INDEX), "shutdown"],
        description="关闭 MuMu 实例",
    )

    deadline = time.monotonic() + max(0, settings.MUMU_SHUTDOWN_TIMEOUT)
    while True:
        if not any(
            check_device_ready(device, require_boot=False)
            for device in settings.ADB_DEVICES
        ):
            logger.info("[MuMu] 实例已关闭")
            return True
        if time.monotonic() >= deadline:
            logger.error(
                "[MuMu] 等待实例关闭超时：%s",
                ", ".join(settings.ADB_DEVICES),
            )
            return False
        time.sleep(1)


def close_main_application() -> bool:
    """强制结束 MuMu 主程序，释放模拟器窗口占用的内存。"""
    if not _process_running(_MAIN_PROCESS_NAME):
        logger.info("[MuMu] 模拟器主程序未运行")
        return True

    logger.info("[MuMu] 关闭模拟器主程序")
    _run_command(
        ["taskkill", "/IM", _MAIN_PROCESS_NAME, "/T", "/F"],
        timeout=10,
        description="关闭 MuMu 主程序",
    )

    deadline = time.monotonic() + _MAIN_CLOSE_TIMEOUT
    while _process_running(_MAIN_PROCESS_NAME):
        if time.monotonic() >= deadline:
            raise MuMuError("MuMu 主程序关闭超时")
        time.sleep(1)

    logger.info("[MuMu] 模拟器主程序已关闭")
    return True


@contextmanager
def emulator_session():
    """复用或启动 MuMu 实例，并在退出时关闭实例和主程序。"""
    _manager_binary()
    _adb_binary()

    original_device = settings.DEVICE
    body_failed = False
    shutdown_errors = []

    try:
        selected = wait_for_ready(poll_manager=True)
        if selected is None:
            launch_instance()
            time.sleep(min(3, max(1, settings.MUMU_POLL_INTERVAL)))
            connect_instance_adb()
            selected = wait_for_ready(
                timeout=settings.MUMU_BOOT_TIMEOUT,
                poll_manager=True,
            )

        if selected is None:
            raise MuMuError(
                "MuMu 已启动，但 ADB 或 Android 未在限定时间内就绪"
            )

        settings.DEVICE = selected
        logger.info("[MuMu] 本轮使用设备：%s", selected)
        yield selected
    except BaseException:
        body_failed = True
        raise
    finally:
        try:
            if not shutdown_instance():
                shutdown_errors.append(MuMuError("MuMu 实例关闭超时"))
        except Exception as exc:
            shutdown_errors.append(exc)
        try:
            close_main_application()
        except Exception as exc:
            shutdown_errors.append(exc)
        settings.DEVICE = original_device

        if shutdown_errors:
            message = "；".join(str(error) for error in shutdown_errors)
            if body_failed:
                logger.error("[MuMu] 关闭 MuMu 失败：%s", message)
            else:
                raise MuMuError(message)
