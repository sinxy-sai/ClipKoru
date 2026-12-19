# 第三方组件

ClipKoru 自有代码使用 [MIT 许可证](LICENSE)。第三方组件各自适用其原始许可证。此仓库包含源代码、资源和[第三方声明](third_party/)，本地构建生成的程序目录不随 Git 提交。

| 组件 | 用途 | 相关文件 |
| --- | --- | --- |
| [Python](https://www.python.org/) | 运行时、SQLite、本机 HTTP 接口和文件选择窗口 | [Python 许可](third_party/Python-LICENSE.txt) |
| [pywebview](https://github.com/r0x0r/pywebview) | 使用系统的 [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/) 显示 Windows 桌面窗口 | [pywebview 许可](third_party/pywebview-LICENSE.txt) |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | 哔哩哔哩和 X 的媒体解析 | [yt-dlp 许可](third_party/yt_dlp-LICENSE.txt) |
| [Requests](https://github.com/psf/requests)、[Brotli](https://github.com/google/brotli) | HTTP 传输和解压 | [Requests 许可](third_party/requests-LICENSE.txt) · [声明](third_party/requests-NOTICE.txt) · [Brotli 许可](third_party/brotli-LICENSE.txt) |
| [Pillow](https://github.com/python-pillow/Pillow) | 图像解码、格式校验和缩略图 | [Pillow 许可](third_party/pillow-LICENSE.txt) |
| [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) | 查找并调用 FFmpeg | [imageio-ffmpeg 许可](third_party/imageio_ffmpeg-LICENSE.txt) |
| [PyInstaller](https://pyinstaller.org/) | 构建 Windows 便携程序 | [许可与例外条款](third_party/pyinstaller-COPYING.txt) |

## FFmpeg

ClipKoru 将 [FFmpeg](https://ffmpeg.org/) 作为独立进程运行。已验证的 Windows x64 环境使用 imageio-ffmpeg 附带的 Gyan 构建。具体版本、构建选项和许可输出见[构建记录](third_party/ffmpeg-build.txt)，另附 [GPL v3 文本](third_party/GPL-v3.txt)。上游提供 [FFmpeg 源码](https://ffmpeg.org/releases/) 和 [Gyan 构建信息](https://www.gyan.dev/ffmpeg/builds/)。

运行和构建依赖分别列在 [requirements.txt](requirements.txt) 和 [requirements-dev.txt](requirements-dev.txt)。更新依赖或分发程序时，请按实际包含的版本复核声明。平台名称和标识仅用于说明支持的来源，ClipKoru 是独立项目。
