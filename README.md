# 千羽下载器 · Qianyu Downloader

> **下载 / Download**：[Release v3.2 · Windows x64 安装包](https://github.com/cvxiaoqian/qianyu-downloader/releases/latest)　（安装包在 Release 里拆成 .001 / .002 两卷，下载同目录的 `merge-and-install.bat` 双击即可合并安装）　｜　免安装版直接取仓库里的 `千羽下载器.exe`

轻量多协议下载客户端，Python + Tkinter 单文件实现，Windows 下可打包为免安装 exe。
A lightweight multi-protocol download client built with Python + Tkinter, packaged as a portable single-file exe for Windows.

---

## 中文说明

### 项目简介
千羽下载器是一个自制桌面下载工具：界面用 Tkinter 自绘（无系统标题栏），下载核心基于多线程分片 + 断点续传；BT / 磁力交给内置开源引擎 aria2c，eMule（ed2k）交给内置开源引擎 aMule 3.2.0。全程不调用迅雷等商业客户端。

### 最近更新（v3.2）
- 下载完成提示音：内置 2 秒 `done.mp3`，HTTP / FTP / 磁力 / BT 完成后自动播放，可在设置里关闭
- 新增「导入种子」按钮（支持多选）与 `.torrent` 拖拽下载（Windows 原生拖放，无第三方依赖）
- 修复下载超一分钟无响应（校验阶段不再被误判为卡住，重连阈值 180 秒）
- 修复任务不动 / 速度反复 0 B/s（启动、任务启动前、退出时清理 aria2 孤儿进程，避免多进程争抢同一批文件）
- 修复 BT 进度虚高（只显示 aria2 自报字节）、速度显示改为 5 秒滑动平均
- BT 端口改为 6881–6999 自选，避免并发端口冲突报「资源不存在」
- 新增崩溃日志 `data/crash.log`、`data/error.log`
- 卸载完成后自动关闭窗口并删除安装目录（含卸载程序本体）

### 主要功能
- 传统下载：HTTP / HTTPS / FTP 直链，多线程分片、断点续传、真实字节校验（下成 0 字节直接报错）
- BT / 磁力：`.torrent` 与 `magnet:`，内置 aria2c，自动补 tracker
- eMule / ed2k：内置开源 aMule 3.2.0（GPL-2.0），后台无窗口运行，完成后自动把文件搬回下载目录
- 剪贴板识别、磁力与种子系统关联接管、单实例投递
- 自绘界面：无标题栏、窗口按钮融合、四套主题（白 / 黑 / 暖 / 粉），粉色主题为整窗二次元壁纸（80% 不透明度）
- 设置：线程数、同时任务数、全局限速、BT 端口、代理、下载目录、提示音

### 运行与打包
```bash
python dlx.py            # 直接跑源码（Python 3.9+，仅用标准库）

pyinstaller --noconfirm --onefile --windowed --name "千羽下载器" --icon app.ico dlx.py
```

### 目录结构
```
qianyu-downloader/
├─ dlx.py              主源码（界面 + 下载核心）
├─ installer.py        安装 / 卸载程序源码
├─ 千羽下载器.exe        免安装主程序（PyInstaller onefile）
├─ aria2c.exe          BT / 磁力引擎
├─ app.ico / logo.png / logo_light.png / char.png / thumb_pink.png
├─ bg_list.png / bg_win.png   粉色主题壁纸母图
├─ 使用说明.txt        中文使用说明
├─ README.md / FILE_DESCRIPTIONS.md
└─ .gitignore
```

### 未入库的两个大件
- `amule/`：eD2k 引擎，官方 aMule 3.2.0 Windows x64 便携版，解压后保持 `amule\amule-portable-x64\bin\` 结构（里面需有 `amuled.exe`、`amulecmd.exe`）
- `安装包/`：安装与卸载程序产物（约 78 MB），体积过大不入仓，已在 [Release v3.2](https://github.com/cvxiaoqian/qianyu-downloader/releases/latest) 分发

> 没有 `amule/` 时程序不会假激活：ed2k 任务会红字提示「缺少内置 eD2k 引擎」。

---

## English

### Overview
Qianyu Downloader is a self-built desktop download manager. The UI is drawn by Tkinter (frameless window with a custom title bar) and the transport layer does multi-threaded segmented downloading with resume. BitTorrent / magnet links are handled by the bundled open-source aria2c engine, and eMule (ed2k) links by the bundled open-source aMule 3.2.0. No commercial clients such as Xunlei are launched at any point.

### Features
- Plain downloads: HTTP / HTTPS / FTP with multi-threaded segments, resume, and real byte verification (zero-byte results are reported as errors)
- BitTorrent / magnet via aria2c, trackers appended automatically
- eMule / ed2k via bundled open-source aMule 3.2.0 (GPL-2.0), headless, finished files moved back to your download folder
- Clipboard detection, system association takeover for magnet / torrent links, single-instance hand-off
- Custom-drawn UI: frameless window, fused window buttons, four themes (Light / Dark / Warm / Pink); the Pink theme paints a full-window anime wallpaper at 80% opacity
- Settings: thread count, concurrent tasks, global speed limit, BT port, proxy, download folder, notification sound

### Run & Build
```bash
python dlx.py

pyinstaller --noconfirm --onefile --windowed --name "QianyuDownloader" --icon app.ico dlx.py
```

### Download
See [Release v3.2](https://github.com/cvxiaoqian/qianyu-downloader/releases/latest) for the Windows x64 installer, or grab the portable `千羽下载器.exe` from this repository.

### Not committed
- `amule/`: the eD2k engine — official aMule 3.2.0 Windows x64 portable build, keep the `amule\amule-portable-x64\bin\` layout (`amuled.exe`, `amulecmd.exe`)
- `安装包/`: installer / uninstaller output (~78 MB), distributed through [Release v3.2](https://github.com/cvxiaoqian/qianyu-downloader/releases/latest)

> Without `amule/` the app does not fake anything: ed2k tasks report “missing built-in eD2k engine” in red.

### Per-file reference
See `FILE_DESCRIPTIONS.md` for a bilingual description of every file.
