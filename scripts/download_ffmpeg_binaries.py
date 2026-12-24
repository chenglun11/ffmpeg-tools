#!/usr/bin/env python3
"""下载各平台的 FFmpeg 静态编译二进制文件到资源目录。

用法：
    python scripts/download_ffmpeg_binaries.py            # 只下载当前平台
    python scripts/download_ffmpeg_binaries.py --all      # 下载所有平台
    python scripts/download_ffmpeg_binaries.py win64      # 下载指定平台

失败时以非零退出码结束，便于 CI 检测。
"""

import argparse
import asyncio
import sys
from pathlib import Path

# Windows 控制台默认 cp1252 编码，无法输出中文，强制切到 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
RESOURCES_DIR = PROJECT_ROOT / "src" / "ffmpeg_tui" / "resources" / "ffmpeg"

sys.path.insert(0, str(PROJECT_ROOT / "src"))
from ffmpeg_tui.ffmpeg_sources import PLATFORMS, current_platform, install_ffmpeg  # noqa: E402


def download_platform(plat: str) -> None:
    """使用与应用相同的主备源，支持跨平台构建。"""
    if plat not in PLATFORMS:
        raise RuntimeError(f"未知平台: {plat}")
    print(f"\n[{plat}]")
    path = asyncio.run(install_ffmpeg(plat, RESOURCES_DIR / plat, status=print))
    print(f"  ✓ 完成 ({path})")


def main() -> int:
    parser = argparse.ArgumentParser(description="下载 FFmpeg 二进制文件")
    parser.add_argument(
        "platform",
        nargs="?",
        help="指定平台（如 win64、darwin-arm64）。默认只下载当前平台",
    )
    parser.add_argument(
        "--all", action="store_true", help="下载所有平台（用于本地全量打包）"
    )
    args = parser.parse_args()

    print("=" * 60)
    print("下载 FFmpeg 静态编译二进制文件")
    print("=" * 60)
    print(f"目标目录: {RESOURCES_DIR}")

    if args.all:
        targets = list(PLATFORMS)
    elif args.platform:
        targets = [args.platform]
    else:
        targets = [current_platform()]

    print(f"目标平台: {', '.join(targets)}")

    failed: list[str] = []
    for plat in targets:
        try:
            download_platform(plat)
        except Exception as e:
            print(f"  ✗ 错误: {e}")
            failed.append(plat)

    print("\n" + "=" * 60)
    if failed:
        print(f"失败的平台: {', '.join(failed)}")
        print("=" * 60)
        return 1

    print("全部完成！")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
