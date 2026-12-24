"""Shared FFmpeg sources and installer for the application and release builds."""

import hashlib
import lzma
import platform
import shutil
import tarfile
import tempfile
import zipfile
import zlib
from pathlib import Path
from typing import Callable

import httpx

# imageio-ffmpeg 0.8.2 release artifacts, pinned to the SHA-256 published by PyPI.
_WHEELS = {
    "darwin-x86_64": (
        "https://files.pythonhosted.org/packages/9a/ba/3fec33193ac1ac28eb1a096d753955fa1db6cb09affc9eb935f3f6abbb2f/"
        "imageio_ffmpeg-0.8.2-py3-none-macosx_10_13_x86_64.whl",
        "f9cbd6416cf0238f0e94167d91b3326b22d4588eeae1fd788c2e7cac9fc0c7c5",
    ),
    "darwin-arm64": (
        "https://files.pythonhosted.org/packages/dc/4d/6dd3d55215c69761ffcdd5042ac761cc8b70f2777f363e0e7850336523d0/"
        "imageio_ffmpeg-0.8.2-py3-none-macosx_12_0_arm64.whl",
        "113f7c0b6ea4bbc67005ddb0d8b63ed27a35b01c13c79ea9c459442f627aa4f3",
    ),
    "linux-arm64": (
        "https://files.pythonhosted.org/packages/1f/bb/215ed2738b3bc7ecfd2021d6017fcecfdd596615ff2ee4316e04ddd34868/"
        "imageio_ffmpeg-0.8.2-py3-none-manylinux_2_28_aarch64.whl",
        "adc2265a001ea60b92b11898c01e47a4d1f3ff8443d7d5992c8e907dbfe8da92",
    ),
    "linux-x86_64": (
        "https://files.pythonhosted.org/packages/5d/14/3b70aad546d18016d41ab45f41046ea0ab857a9b353fdf12f3f07a7a6f15/"
        "imageio_ffmpeg-0.8.2-py3-none-manylinux_2_28_x86_64.whl",
        "4749aa8d7c46c0c194373e97d0dba0b8cee66cd1c4fcea84a91ac37d46f79dc1",
    ),
    "win64": (
        "https://files.pythonhosted.org/packages/d9/07/73b19acba7237928a8199c5526d9370b842bf51db457c4cbe835d7d2b9cd/"
        "imageio_ffmpeg-0.8.2-py3-none-win_amd64.whl",
        "c5d528e1daa9c17c71d7a600c31e1a0983ca739a20dd014159b2b7431b0b1ea7",
    ),
}

# Keep the builds containing ffprobe on Windows and Linux.
_BUNDLES = {
    "win64": "win64-gpl.zip",
    "linux-x86_64": "linux64-gpl.tar.xz",
    "linux-arm64": "linuxarm64-gpl.tar.xz",
}
PLATFORMS = tuple(_WHEELS)


def platform_key(system: str, machine: str) -> str:
    system = {"macos": "darwin"}.get(system.lower(), system.lower())
    arch = {"amd64": "x86_64", "aarch64": "arm64"}.get(machine.lower(), machine.lower())
    key = "win64" if system == "windows" and arch in ("arm64", "x86_64") else f"{system}-{arch}"
    if key not in PLATFORMS:
        raise ValueError(f"不支持的平台或架构：{system}/{arch}")
    return key


def current_platform() -> str:
    return platform_key(platform.system(), platform.machine())


def download_urls(key: str) -> tuple[str, str]:
    wheel, _ = _WHEELS[key]
    if key in _BUNDLES:
        primary = (
            "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
            "ffmpeg-master-latest-" + _BUNDLES[key]
        )
    else:
        primary = (
            "https://github.com/imageio/imageio-ffmpeg/releases/download/v0.8.2/"
            + wheel.rsplit("/", 1)[1]
        )
    return primary, wheel


def _extract(archive: Path, key: str) -> list[Path]:
    """Copy only regular binaries to fixed names, never extract archive paths."""
    suffix = ".exe" if key == "win64" else ""
    names = ("ffmpeg" + suffix, "ffprobe" + suffix)
    binaries = []

    def copy(name, stream):
        path = archive.parent / name
        with stream, path.open("wb") as output:
            shutil.copyfileobj(stream, output)
        if not suffix:
            path.chmod(0o755)
        binaries.append(path)

    if archive.name.endswith(".tar.xz"):
        with tarfile.open(archive, "r:xz") as tar:
            for member in tar:
                name = Path(member.name).name
                if member.isfile() and name in names:
                    copy(name, tar.extractfile(member))
    else:
        with zipfile.ZipFile(archive) as package:
            for member in package.infolist():
                if member.is_dir():
                    continue
                name = Path(member.filename).name
                if archive.suffix == ".whl":
                    if not member.filename.startswith("imageio_ffmpeg/binaries/ffmpeg-"):
                        continue
                    name = names[0]
                if name in names:
                    copy(name, package.open(member))
    if archive.parent / names[0] not in binaries:
        raise ValueError("压缩包中缺少 FFmpeg")
    return binaries


async def install_ffmpeg(
    key: str,
    destination: Path,
    progress: Callable[[int, int | None], None] | None = None,
    status: Callable[[str], None] | None = None,
    verify: Callable[[Path], bool] | None = None,
) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    executable = "ffmpeg.exe" if key == "win64" else "ffmpeg"
    errors = []
    async with httpx.AsyncClient(
        follow_redirects=True, timeout=httpx.Timeout(30, connect=10)
    ) as client:
        for label, url in zip(("GitHub", "PyPI"), download_urls(key)):
            if status:
                status("正在连接 GitHub…" if not errors else "主源失败，正在切换到 PyPI 备用源…")
            with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
                archive = Path(temp) / url.rsplit("/", 1)[1]
                try:
                    digest = hashlib.sha256()
                    async with client.stream("GET", url) as response:
                        response.raise_for_status()
                        total = int(response.headers.get("content-length", 0)) or None
                        with archive.open("wb") as output:
                            async for chunk in response.aiter_bytes(65536):
                                output.write(chunk)
                                digest.update(chunk)
                                if progress:
                                    progress(output.tell(), total)
                    if archive.suffix == ".whl" and digest.hexdigest() != _WHEELS[key][1]:
                        raise ValueError("文件 SHA-256 校验失败")
                    binaries = _extract(archive, key)
                    if verify and not verify(Path(temp) / executable):
                        raise ValueError("FFmpeg 无法运行")
                except (
                    httpx.HTTPError,
                    ValueError,
                    zipfile.BadZipFile,
                    tarfile.TarError,
                    EOFError,
                    lzma.LZMAError,
                    zlib.error,
                ) as exc:
                    reason = (
                        f"HTTP {exc.response.status_code}"
                        if isinstance(exc, httpx.HTTPStatusError)
                        else str(exc)
                    )
                    errors.append(f"{label}：{reason or type(exc).__name__}")
                    continue
                for binary in binaries:
                    binary.replace(destination / binary.name)
                return destination / executable
    raise RuntimeError("所有 FFmpeg 下载源均失败。\n" + "\n".join(errors))
