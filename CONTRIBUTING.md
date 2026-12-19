# 参与 ClipKoru 开发

## 报告问题

请说明 ClipKoru 版本、Windows 版本、桌面或 Web 模式、平台、可复现步骤、预期结果和实际提示。平台返回的播放地址常带有临时签名。请使用示例数据，隐藏查询参数、Cookie、个人目录和未公开的作品。

## 本地环境

在 Windows x64 上使用 Python 3.12。进入项目根目录后运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe main.py --web --data-dir .\data
```

`--data-dir` 只隔离配置与记录。测试下载前，请在界面选择单独的保存目录。若要检查桌面窗口，去掉 `--web`。本地启动脚本优先使用 `dist` 中的成品，调试源代码时请直接运行 `main.py`。

## 从哪里开始

| 路径 | 职责 |
| --- | --- |
| `clipkoru/links.py`、`network.py` | 解析分享文案，检查短链跳转和媒体域名 |
| `clipkoru/extract.py`、`model.py` | 将平台数据转换为作品、视频流和图片列表 |
| `clipkoru/download.py` | 传输、校验、文件命名和 FFmpeg 处理 |
| `clipkoru/service.py`、`paths.py` | 队列、设置、SQLite 记录和旧版路径兼容 |
| `clipkoru/server.py`、`main.py` | 本机 HTTP 接口、会话检查和 WebView2 窗口 |
| `clipkoru/ui/`、`assets/` | 页面、交互、量化线场、SVG 和 Windows 图标 |

## 验证修改

```powershell
.\.venv\Scripts\python.exe -m ruff check clipkoru tests main.py build.py
.\.venv\Scripts\python.exe -m ruff format --check clipkoru tests main.py build.py
.\.venv\Scripts\python.exe -m pytest
```

自动化测试使用模拟数据和临时目录，无需登录或请求真实平台。新增解析规则时，请补充正常输入、缺少字段和错误输入的样例。更新 yt-dlp 后，重点复测 B 站分离音视频和 X 混合媒体。手动验证步骤见[验证清单](docs/verification.md)。

在提交拉取请求前，请说明修改解决了什么问题、如何验证以及仍有哪些限制。界面改动欢迎附带已隐去个人信息的截图。请勿提交运行日志、数据库、真实分享参数、下载内容或打包结果。

## 构建 Windows 便携目录

先退出正在使用 `dist\ClipKoru` 的程序。构建会重建该目录。

```powershell
.\.venv\Scripts\python.exe build.py
.\dist\ClipKoru\ClipKoru.exe
```

保留 `ClipKoru.exe` 旁的 `_internal` 目录。若需分发构建产物，请检查依赖版本、[许可与声明](THIRD_PARTY.md)和实际随包提供的文件。
