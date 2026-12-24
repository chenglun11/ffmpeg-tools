"""FFmpeg installation detection, download, and management."""

import platform
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Optional

from ffmpeg_tui.config import FFMPEG_DIR
from ffmpeg_tui.ffmpeg_sources import current_platform, install_ffmpeg

# Subdirectory for extracted binaries
_BIN_DIR = FFMPEG_DIR / "bin"

# Suffix for executables on the current platform
_EXE_SUFFIX = ".exe" if platform.system() == "Windows" else ""


def _get_bundled_ffmpeg_path() -> Optional[Path]:
    """返回内置的 FFmpeg 二进制文件路径（如果存在）。"""
    try:
        # 确定当前平台
        system = platform.system().lower()
        machine = platform.machine().lower()

        if system == "darwin":
            platform_dir = "darwin-arm64" if machine == "arm64" else "darwin-x86_64"
        elif system == "windows":
            platform_dir = "win64"
        elif system == "linux":
            platform_dir = "linux-arm64" if machine == "aarch64" else "linux-x86_64"
        else:
            return None

        # 获取资源目录（支持打包后的应用）
        import sys
        if getattr(sys, 'frozen', False):
            # PyInstaller 打包后 - _MEIPASS 下直接是 ffmpeg_tui/
            base_path = Path(sys._MEIPASS) / "ffmpeg_tui"
            print(f"[DEBUG] Frozen mode, looking in: {base_path}")
        else:
            # 开发模式 - 从当前文件向上找到 ffmpeg_tui/
            base_path = Path(__file__).parent.parent
            print(f"[DEBUG] Dev mode, base_path: {base_path}")

        bundled_ffmpeg = base_path / "resources" / "ffmpeg" / platform_dir / f"ffmpeg{_EXE_SUFFIX}"
        print(f"[DEBUG] Looking for bundled FFmpeg at: {bundled_ffmpeg}")
        print(f"[DEBUG] File exists: {bundled_ffmpeg.is_file()}")

        if bundled_ffmpeg.is_file():
            return bundled_ffmpeg
    except Exception as e:
        print(f"[DEBUG] Exception in _get_bundled_ffmpeg_path: {e}")

    return None


class FFmpegManager:
    """Manage FFmpeg detection, download, and installation."""

    def __init__(self) -> None:
        self._ffmpeg_path: Optional[Path] = None
        self._ffprobe_path: Optional[Path] = None

    # ------------------------------------------------------------------
    # Detection
    # ------------------------------------------------------------------

    def check_installation(self) -> bool:
        """Return True if a usable FFmpeg is found (bundled, local dir, or system PATH)."""
        self._ffmpeg_path = self._ffprobe_path = None
        # 1. Check bundled FFmpeg first (内置版本优先)
        bundled_ffmpeg = _get_bundled_ffmpeg_path()
        if bundled_ffmpeg is not None and self.verify_installation(bundled_ffmpeg):
            self._ffmpeg_path = bundled_ffmpeg
            # 查找同目录下的 ffprobe
            bundled_ffprobe = bundled_ffmpeg.parent / f"ffprobe{_EXE_SUFFIX}"
            self._ffprobe_path = bundled_ffprobe if bundled_ffprobe.is_file() else None
            return True

        # 2. Check local installation directory
        local_ffmpeg = _BIN_DIR / f"ffmpeg{_EXE_SUFFIX}"
        local_ffprobe = _BIN_DIR / f"ffprobe{_EXE_SUFFIX}"

        if local_ffmpeg.is_file() and self.verify_installation(local_ffmpeg):
            self._ffmpeg_path = local_ffmpeg
            self._ffprobe_path = local_ffprobe if local_ffprobe.is_file() else None
            return True

        # Finder launches usually omit the Homebrew bin directories from PATH.
        search = shutil.which("ffmpeg")
        candidates = [Path(search)] if search else []
        if platform.system() == "Darwin":
            candidates.extend([Path("/opt/homebrew/bin/ffmpeg"), Path("/usr/local/bin/ffmpeg")])
        for path in candidates:
            if path.is_file() and self.verify_installation(path):
                self._ffmpeg_path = path
                probe = path.with_name(f"ffprobe{_EXE_SUFFIX}")
                other = shutil.which("ffprobe")
                self._ffprobe_path = probe if probe.is_file() else Path(other) if other else None
                return True

        return False

    def get_ffmpeg_path(self) -> Optional[Path]:
        """Return the path to the ffmpeg executable, or None if not found."""
        if self._ffmpeg_path is None:
            self.check_installation()
        return self._ffmpeg_path

    def get_ffprobe_path(self) -> Optional[Path]:
        """Return the path to the ffprobe executable, or None if not found."""
        if self._ffprobe_path is None:
            self.check_installation()
        return self._ffprobe_path

    def get_version(self) -> Optional[str]:
        """Return the FFmpeg version string, or None if unavailable."""
        ffmpeg = self.get_ffmpeg_path()
        if ffmpeg is None:
            return None
        try:
            result = subprocess.run(
                [str(ffmpeg), "-version"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode != 0:
                return None
            # First line looks like: "ffmpeg version N-... Copyright ..."
            first_line = result.stdout.split("\n", 1)[0]
            return first_line
        except (subprocess.SubprocessError, OSError):
            return None

    def get_supported_formats(self) -> dict[str, str]:
        """Return a dict mapping format name to description for supported formats.

        Runs ``ffmpeg -formats`` and parses the output.  Returns an empty dict
        if FFmpeg is not available.
        """
        ffmpeg = self.get_ffmpeg_path()
        if ffmpeg is None:
            return {}
        try:
            result = subprocess.run(
                [str(ffmpeg), "-formats"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if result.returncode != 0:
                return {}
        except (subprocess.SubprocessError, OSError):
            return {}

        formats: dict[str, str] = {}
        # Lines look like: " DE avi             AVI (Audio Video Interleaved)"
        parsing = False
        for line in result.stdout.splitlines():
            stripped = line.strip()
            if stripped.startswith("--"):
                parsing = True
                continue
            if not parsing or not stripped:
                continue
            parts = stripped.split(None, 2)
            if len(parts) >= 3 and any(c in parts[0] for c in "DE"):
                formats[parts[1]] = parts[2]
        return formats

    def get_supported_codecs(self) -> dict[str, str]:
        """Return a dict mapping codec name to description for supported codecs.

        Runs ``ffmpeg -codecs`` and parses the output.  Returns an empty dict
        if FFmpeg is not available.
        """
        ffmpeg = self.get_ffmpeg_path()
        if ffmpeg is None:
            return {}
        try:
            result = subprocess.run(
                [str(ffmpeg), "-codecs"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if result.returncode != 0:
                return {}
        except (subprocess.SubprocessError, OSError):
            return {}

        codecs: dict[str, str] = {}
        # Lines look like: " DEV.LS h264       H.264 / AVC / MPEG-4 AVC ..."
        parsing = False
        for line in result.stdout.splitlines():
            stripped = line.strip()
            if stripped.startswith("--"):
                parsing = True
                continue
            if not parsing or not stripped:
                continue
            parts = stripped.split(None, 2)
            if len(parts) >= 3 and len(parts[0]) >= 6:
                codecs[parts[1]] = parts[2]
        return codecs

    # ------------------------------------------------------------------
    # Download & install
    # ------------------------------------------------------------------

    async def download_ffmpeg(
        self,
        progress_callback: Optional[Callable[[int, Optional[int]], None]] = None,
        status_callback: Optional[Callable[[str], None]] = None,
    ) -> Path:
        """Download and validate FFmpeg before replacing the local installation."""
        self._ffmpeg_path = await install_ffmpeg(
            current_platform(), _BIN_DIR, progress_callback, status_callback,
            verify=self.verify_installation,
        )
        probe = _BIN_DIR / f"ffprobe{_EXE_SUFFIX}"
        self._ffprobe_path = probe if probe.is_file() else None
        return self._ffmpeg_path

    @staticmethod
    def verify_installation(path: Path) -> bool:
        """Return True if *path* points to a working ffmpeg binary."""
        try:
            result = subprocess.run(
                [str(path), "-version"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result.returncode == 0
        except (subprocess.SubprocessError, OSError):
            return False
