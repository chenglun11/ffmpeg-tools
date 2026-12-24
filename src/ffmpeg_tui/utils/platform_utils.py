import platform
from pathlib import Path
from platformdirs import user_data_dir, user_config_dir, user_log_dir

from ffmpeg_tui.ffmpeg_sources import download_urls, platform_key

APP_NAME = "ffmpeg-tui"

def get_platform() -> str:
    """返回当前平台标识: 'windows', 'macos', 'linux'"""
    system = platform.system().lower()
    if system == "darwin":
        return "macos"
    return system

def get_arch() -> str:
    """返回 CPU 架构: 'x86_64', 'arm64'"""
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        return "x86_64"
    if machine in ("arm64", "aarch64"):
        return "arm64"
    return machine

def get_download_url(plat: str | None = None, arch: str | None = None) -> str:
    """返回当前平台的 FFmpeg 主下载地址。"""
    return download_urls(platform_key(plat or get_platform(), arch or get_arch()))[0]

def get_data_dir() -> Path:
    """获取应用数据目录"""
    path = Path(user_data_dir(APP_NAME))
    path.mkdir(parents=True, exist_ok=True)
    return path

def get_config_dir() -> Path:
    """获取配置目录"""
    path = Path(user_config_dir(APP_NAME))
    path.mkdir(parents=True, exist_ok=True)
    return path

def get_log_dir() -> Path:
    """获取日志目录"""
    path = Path(user_log_dir(APP_NAME))
    path.mkdir(parents=True, exist_ok=True)
    return path
