# 千羽下载器 · Qianyu Downloader

轻量多协议下载客户端，Python + Tkinter 单文件实现，可在 Windows 上打包为免安装 exe。
A lightweight multi-protocol download client built with Python + Tkinter, packaged as a portable single-file exe for Windows.

---

## 中文说明

### 项目简介
千羽下载器是一个自制桌面下载工具：界面用 Tkinter 自绘（无系统标题栏），下载核心基于多线程分片 + 断点续传，BT / 磁力交给内置的开源引擎 aria2c，eMule（ed2k）交给内置的开源引擎 aMule 3.2.0。全程不调用迅雷等商业客户端。

### 主要功能
- 传统下载：HTTP / HTTPS / FTP 直链，多线程分片、断点续传、真实字节校验（下成 0 字节会直接报错）
- BT / 磁力：`.torrent` 文件与 `magnet:` 链接，内置 aria2c 引擎，自动补 tracker
- eMule / ed2k：内置开源 aMule 3.2.0（GPL-2.0），后台无窗口运行，完成后自动把文件搬回下载目录
- 剪贴板识别、磁力与种子系统关联接管、单实例投递（重复打开链接自动进当前窗口）
- 自绘界面：无标题栏、窗口按钮融合、四个界面主题（白色 / 黑色 / 暖色 / 粉色），粉色主题为整窗二次元壁纸
- 设置项：线程数、同时任务数、全局限速、BT 端口、代理、下载目录、提示音

### 运行与打包
```bash
# 直接运行源码（需 Python 3.9+，仅用标准库）
python dlx.py

# 打包免安装 exe
pyinstaller --noconfirm --onefile --windowed --name "QianyuDownloader" --icon app.ico dlx.py
```

### 依赖与素材
- 运行依赖：Python 标准库；`aria2c.exe`（BT 引擎）、`amule/`（eD2k 引擎）为外部开源二进制
- 素材：`app.ico`、`logo.png`、`logo_light.png`、`char.png`、`bg_list.png`、`bg_win.png`、`thumb_pink.png`
- 图标与壁纸为本地素材文件，见 `FILE_DESCRIPTIONS.md` 的说明

---

## English

### Overview
Qianyu Downloader is a self-built desktop download manager. The UI is drawn by Tkinter (frameless window with a custom title bar), the transport layer does multi-threaded segmented downloading with resume support, BitTorrent / magnet links are handled by the bundled open-source engine `aria2c`, and eMule (ed2k) links are handled by the bundled open-source `aMule 3.2.0`. No commercial clients such as Xunlei are launched at any point.

### Features
- Plain downloads: HTTP / HTTPS / FTP with multi-threaded segments, resume, and real byte verification (zero-byte results are reported as errors)
- BitTorrent / magnet: `.torrent` files and `magnet:` links via bundled `aria2c`, trackers appended automatically
- eMule / ed2k: bundled open-source `aMule 3.2.0` (GPL-2.0), runs headless in the background and moves finished files back to your download folder
- Clipboard link detection, system association takeover for magnet / torrent links, single-instance hand-off
- Custom-drawn UI: frameless window, fused window buttons, four themes (Light / Dark / Warm / Pink); the Pink theme paints a full-window anime wallpaper
- Settings: thread count, concurrent tasks, global speed limit, BT port, proxy, download folder, notification sound

### Run & Build
```bash
python dlx.py

pyinstaller --noconfirm --onefile --windowed --name "QianyuDownloader" --icon app.ico dlx.py
```

### Dependencies & assets
- Runtime: Python standard library; `aria2c.exe` (BT engine) and `amule/` (eD2k engine) are external open-source binaries
- Assets: `app.ico`, `logo.png`, `logo_light.png`, `char.png`, `bg_list.png`, `bg_win.png`, `thumb_pink.png`
- See `FILE_DESCRIPTIONS.md` for a bilingual description of every file

---

## 目录结构 · Repository layout

```
qianyu-downloader/
├─ dlx.py                  主源码（界面 + 下载核心） / main source (UI + download core)
├─ installer/installer.py  安装与卸载程序源码 / installer & uninstaller source
├─ 使用说明.txt            中文使用说明 / Chinese user guide
├─ README.md               项目说明（中英） / project readme (zh + en)
├─ FILE_DESCRIPTIONS.md    逐文件中英文说明 / per-file bilingual descriptions
└─ .gitignore              忽略规则 / ignore rules
```

> 二进制与图片素材（exe、aria2c、amule、ico/png）体积较大，未纳入源码提交；需要的话可在 Releases 中分发。
> Binaries and image assets (exe, aria2c, amule, ico/png) are large and are not committed with the source; distribute them via Releases if needed.
