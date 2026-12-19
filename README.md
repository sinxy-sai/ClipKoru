<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="clipkoru/ui/brand/ClipKoru-Dark.svg">
    <img src="clipkoru/ui/brand/ClipKoru-Light.svg" width="92" height="92" alt="ClipKoru">
  </picture>
</p>

<h1 align="center">ClipKoru</h1>

<p align="center">
  把分享链接里的视频、图集、封面和音频保存到电脑。<br>
  A local media downloader for Douyin, Xiaohongshu, Bilibili and X.
</p>

<p align="center">
  <a href="https://github.com/sinxy-sai/ClipKoru/actions/workflows/ci.yml"><img src="https://github.com/sinxy-sai/ClipKoru/actions/workflows/ci.yml/badge.svg" alt="Windows CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-007c64" alt="MIT"></a>
  <img src="https://img.shields.io/badge/Python-3.12-28658c" alt="Python 3.12">
</p>

<p align="center">
  <strong><a href="https://github.com/sinxy-sai/ClipKoru/releases/download/v1.1.0/ClipKoru-v1.1.0-Windows-x64.zip">下载 Windows x64 便携版 · v1.1.0</a></strong> ·
  <a href="https://github.com/sinxy-sai/ClipKoru/releases/tag/v1.1.0">版本说明</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#支持的平台">支持的平台</a> ·
  <a href="#常见问题">常见问题</a> ·
  <a href="CONTRIBUTING.md">参与开发</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/preview-dark.png">
  <img src="docs/preview.png" width="100%" alt="ClipKoru 新建下载页面，可粘贴分享文案、导入 TXT、选择下载内容和调整保存位置">
</picture>

ClipKoru 在 Windows 桌面和本机浏览器里使用同一套界面。你可以直接粘贴多段分享文案，解析后按作品选择要保存的内容。合并音视频、提取音频和整理文件都在本机完成。

## 快速开始

### Windows 便携版

**[下载 ClipKoru v1.1.0 · Windows x64 ZIP](https://github.com/sinxy-sai/ClipKoru/releases/download/v1.1.0/ClipKoru-v1.1.0-Windows-x64.zip)**　[版本说明](https://github.com/sinxy-sai/ClipKoru/releases/tag/v1.1.0) · [SHA-256 校验文件](https://github.com/sinxy-sai/ClipKoru/releases/download/v1.1.0/ClipKoru-v1.1.0-Windows-x64.zip.sha256)

完整解压 ZIP，打开 `ClipKoru` 文件夹。请保留与程序同级的 `_internal` 目录。压缩包已包含 Python 运行时和 FFmpeg，无需另行安装 Python 或 Git。

| 使用方式 | 启动入口 | 退出方式 |
| --- | --- | --- |
| Windows 桌面 | 双击 `ClipKoru.exe` | 关闭桌面窗口 |
| 本地网页 | 双击 `启动网页版.cmd` | 在「偏好设置」中选择「停止本地服务」 |

桌面窗口使用 [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/)。若系统缺少该运行时，可以先用网页版。

网页版会打开默认浏览器，默认地址是 [127.0.0.1:17366](http://127.0.0.1:17366)。若端口已占用，请使用程序自动打开的地址。关闭标签页后下载仍会继续。

### 从源码运行

准备 **Windows x64、Python 3.12 和 Git**。在 PowerShell 中运行以下命令。

```powershell
git clone https://github.com/sinxy-sai/ClipKoru.git
cd ClipKoru
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

没有安装 Git 时，可以[下载源码 ZIP](https://github.com/sinxy-sai/ClipKoru/archive/refs/heads/main.zip)，解压后在含有 `main.py` 的文件夹中打开 PowerShell，从第三行开始运行。使用网页模式时，在最后一行的 `main.py` 后加上 `--web`。

下次可以直接双击源码目录里的 `启动桌面版.cmd` 或 `启动网页版.cmd`。前端随程序提供，无需安装 Node.js。

## 第一次下载

1. **粘贴或导入**。复制作品链接或整段分享文案，也可拖入 UTF-8 编码的 TXT。每批最多 20 条链接、32,000 个字符。
2. **选择内容**。视频、图片、封面、音频可以多选。按 `Ctrl + Enter` 解析，指向同一作品的短链和网页链接会合并。
3. **检查结果**。每条作品都能单独调整。比如只想保存某个视频的背景音乐，就在该行只选「音频」。取消全部选项会跳过该条。
4. **下载所选**。队列最多同时处理 3 个作品，可以取消或重试。在「下载记录」中按标题、作者或平台搜索，点击文件夹图标定位文件。

默认保存到 `%USERPROFILE%\Downloads\ClipKoru`。每个作品单独建一个文件夹，同名时自动加序号。输入框下方能更改保存目录、画质和音频格式。

## 支持的平台

| 平台 | 可识别的分享形式 | 下载提示 |
| --- | --- | --- |
| 抖音 | `v.douyin.com` 短链、视频、图文、带 `modal_id` 的网页 | 同一作品的短链和网页入口会合并 |
| 小红书 | `xhslink.com` 短链、`explore` 和 `discovery/item` 笔记 | 请保留分享参数，图集按原顺序编号 |
| 哔哩哔哩 | `b23.tv` 短链、BV / av 视频、指定分 P、动态和 `opus` 图文 | 保留 `?p=2` 等分 P 参数，分离的音视频在本机合并 |
| X | `x.com`、`twitter.com` 公开帖子及 `t.co` 短链 | 支持照片、MP4 视频和图文混合帖子 |

- **视频**保存为 MP4。默认选择最高可用画质，也可优先选择 1080P 或 720P 及以下版本。
- **图片与封面**按实际图片格式保存。纯图文默认选中图片，选择封面时会保存首图。
- **音频**支持 MP3 和 M4A（AAC）。同时选择视频和音频时会复用已下载的数据。

ClipKoru 优先选择平台公开提供的无水印资源。原片内嵌的署名、贴纸和水印会保留。可用内容受平台、地区和访问权限影响，登录专享、会员、加密内容和直播不在支持范围内。请仅下载你有权保存的内容，并遵守平台规则。

## 常见问题

**解析失败怎么办？**

先确认作品能公开访问，再重新复制完整分享链接。小红书分享参数可能过期，X 等平台也可能临时限流。若问题可以稳定复现，请[提交问题](https://github.com/sinxy-sai/ClipKoru/issues/new)，注明平台、版本和错误提示，隐藏签名参数、Cookie 和本机路径。

**本地服务和下载记录保存在哪里？**

服务仅监听 `127.0.0.1`。解析和下载会请求对应平台及媒体服务器。新安装的设置与最近 200 条成功记录保存在 `%LOCALAPPDATA%\ClipKoru\state.sqlite`。清空记录会保留已下载的文件。桌面和网页共享设置与记录，各自运行的队列相互独立。

**如何指定端口或单独的配置目录？**

```powershell
.\.venv\Scripts\python.exe main.py --headless --port 17367 --data-dir .\data
```

手动打开 [127.0.0.1:17367](http://127.0.0.1:17367)。`--data-dir` 用于隔离设置和记录，媒体保存位置仍在界面中选择。

## 开发与许可

开发环境、测试方法和 Windows 打包步骤见 [贡献指南](CONTRIBUTING.md)。项目使用 [yt-dlp](https://github.com/yt-dlp/yt-dlp) 解析部分平台，用 [FFmpeg](https://ffmpeg.org/) 处理音视频。

ClipKoru 采用 [MIT 许可证](LICENSE)。依赖及其许可声明见[第三方组件](THIRD_PARTY.md)。
