# FFmpeg Tools

一个简洁易用的 FFmpeg 图形界面工具，支持视频/音频格式转换、压缩和 WhatsApp 媒体优化。

## 功能特性

- **格式转换** - 支持主流视频/音频格式互转（MP4, MKV, AVI, MOV, MP3, AAC, FLAC 等）
- **视频压缩** - 自定义分辨率、码率、帧率和编码预设，智能预估输出大小
- **Meta 专版** - 针对 WhatsApp Business API 优化的媒体转换（16MB 视频/音频，5MB 图片）
- **自动更新检测** - 启动时自动检查新版本
- **FFmpeg 管理** - 优先从 GitHub Releases 下载，失败时自动切换到 PyPI

## 下载安装

从 [Releases](https://github.com/chenglun11/ffmpeg-tools/releases) 下载对应平台的版本：

每个平台有两种版本，任选一个即可。

- **Bundled 内置版**包含 FFmpeg 和 ffprobe，解压后可离线使用。
- **Lite 轻量版**不包含这两个工具。可将 ffmpeg 和 ffprobe 加入 PATH 后重启应用，或在设置页选择一键自动安装。启动时不会自动下载。macOS 也会检查 Homebrew 的默认安装目录。

| 平台 | 内置版 | 轻量版 |
| --- | --- | --- |
| macOS Apple Silicon | `macOS-Bundled.zip` | `macOS-Lite.zip` |
| Windows x64 | `Windows-Bundled.zip` | `Windows-Lite.zip` |
| Linux x64 | `Linux-Bundled.tar.gz` | `Linux-Lite.tar.gz` |

### macOS
解压后双击 `FFmpegTools.app` 运行。首次打开可能需要在"系统设置 → 隐私与安全性"中允许。

### Windows
解压后双击 `FFmpegTools.exe` 运行。

### Linux
```bash
tar -xzf FFmpegTools-0.4.7-Linux-Bundled.tar.gz
./FFmpegTools/FFmpegTools
```

## 开发

### 环境要求
- Python 3.10+
- PyQt6

### 安装依赖
```bash
pip install -e ".[gui,dev]"
```

### 运行
```bash
python -m ffmpeg_tui.gui
```

### 打包
先下载当前平台的 FFmpeg，再打包应用。构建脚本与设置页共用下载源。macOS 使用 imageio-ffmpeg，Windows 和 Linux 优先使用包含 ffprobe 的 BtbN 构建。若下载包不含 ffprobe，程序会从 GitHub 的 ffmpeg-static 补齐，失败时使用 npm 备用包。两个来源均校验文件摘要。

```bash
python scripts/download_ffmpeg_binaries.py
pyinstaller ffmpeg_gui.spec --noconfirm
```

轻量版无需下载二进制文件，直接运行 `FFMPEG_EDITION=Lite pyinstaller ffmpeg_gui.spec --noconfirm`。

## 技术栈

- **GUI**: PyQt6
- **FFmpeg**: 通过 subprocess 调用
- **打包**: PyInstaller
- **CI/CD**: GitHub Actions

## License

MIT
