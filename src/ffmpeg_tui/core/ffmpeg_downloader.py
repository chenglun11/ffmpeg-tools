"""自动安装界面的进度适配器。"""

from typing import Callable, Optional

from ffmpeg_tui.core.ffmpeg_manager import FFmpegManager


async def download_ffmpeg(
    progress_callback: Optional[Callable[[int, str], None]] = None,
    *,
    raise_on_error: bool = False,
) -> bool:
    """将下载字节数转换为百分比，保留自动安装入口的布尔返回值。"""

    def report(percent: int, message: str) -> None:
        if progress_callback:
            progress_callback(percent, message)

    def progress(downloaded: int, total: Optional[int]) -> None:
        percent = min(99, int(downloaded * 100 / total)) if total else 0
        report(percent, f"下载中：{downloaded / 1024**2:.1f} MB")

    try:
        await FFmpegManager().download_ffmpeg(progress, lambda msg: report(0, msg))
    except (RuntimeError, OSError, ValueError) as exc:
        report(0, f"安装失败：{exc}")
        if raise_on_error:
            raise
        return False
    report(100, "安装完成！")
    return True
