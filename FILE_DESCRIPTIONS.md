# 文件说明（中 / EN）· File descriptions (zh-CN / en)

逐文件说明：左列是路径，中间是中文说明，右列是英文说明。
Per-file reference: path, Chinese description, English description.

## 源码与文档 · Source & docs

| 路径 / Path | 中文说明 | English description |
|---|---|---|
| `dlx.py` | 主程序源码（约 4000 行）：Tkinter 自绘界面、主题系统、HTTP/FTP 多线程分片下载、BT/磁力（aria2c）、eD2k（aMule）、剪贴板识别、系统关联、任务存档 | Main application source (~4,000 lines): custom Tkinter UI, theme system, multi-threaded HTTP/FTP downloading, BitTorrent/magnet via aria2c, eD2k via aMule, clipboard detection, system association, task persistence |
| `installer/installer.py` | 安装 / 卸载程序源码：解包 payload、写注册表卸载项、建桌面与开始菜单快捷方式、VBS 静默自删除 | Installer / uninstaller source: unpacks payload, writes the uninstall registry entry, creates desktop & Start-menu shortcuts, silent VBS self-deletion |
| `使用说明.txt` | 面向用户的中文说明书：界面、支持的下载类型、操作方式、设置项、常见问题 | Chinese end-user guide: UI, supported link types, usage, settings, FAQ |
| `README.md` | 项目主页说明，中英双语：简介、功能、运行与打包、目录结构 | Project home page in Chinese and English: overview, features, run/build, layout |
| `FILE_DESCRIPTIONS.md` | 本文件：每个文件的中英文用途说明 | This file: bilingual purpose description for every file |
| `.gitignore` | Git 忽略规则：运行数据、备份、构建产物、大体积二进制 | Git ignore rules: runtime data, backups, build output, large binaries |

## 素材与二进制 · Assets & binaries

| 路径 / Path | 中文说明 | English description |
|---|---|---|
| `千羽下载器.exe` | 打包后的免安装主程序（PyInstaller onefile），双击即用 | Packaged portable executable (PyInstaller onefile), ready to run |
| `app.ico` | 程序图标（羽毛，透明底），用于 exe、任务栏、快捷方式 | Application icon (feather, transparent background) used by the exe, taskbar and shortcuts |
| `logo.png` | 界面左上角品牌图标（深色版） | Brand logo shown at the top-left of the UI (dark variant) |
| `logo_light.png` | 品牌图标浅色版，供深色主题使用 | Light variant of the brand logo for dark themes |
| `char.png` | 左下角人物立绘（透明底 PNG），显示在总速度上方 | Character illustration (transparent PNG) above the total-speed block |
| `bg_list.png` | 粉色主题壁纸母图（2600×1500，含 20% 淡化与底部渐隐），供最大化窗口分区裁切 | Pink-theme wallpaper master (2600×1500, 20% faded, bottom fade) used for per-region cropping in maximized windows |
| `bg_win.png` | 粉色主题壁纸近尺寸图（1400×807），普通窗口用它拼贴以避免裁切错位 | Near-size pink wallpaper (1400×807) used for normal windows so tiled regions never get clipped |
| `thumb_pink.png` | 设置页「粉色」主题卡的缩略图 | Thumbnail for the “Pink” theme card in Settings |
| `aria2c.exe` | 开源 BT / 磁力下载引擎（外部二进制，随程序分发） | Open-source BitTorrent / magnet engine (external binary, shipped with the app) |
| `amule/` | 开源 eD2k 引擎 aMule 3.2.0 便携版目录（GPL-2.0，后台无窗口运行） | Portable open-source aMule 3.2.0 directory for eD2k (GPL-2.0, runs headless) |
| `data/` | 运行数据：`config.json`（设置）、`tasks.json`（任务列表）、`inbox.json`、`crash.log`；不入库 | Runtime data: `config.json`, `tasks.json`, `inbox.json`, `crash.log`; not committed |
| `安装包/` | 安装程序与卸载程序产物（`*_安装程序_v3.0.exe`、`uninst.exe`）；不入库 | Installer output (`*_setup_v3.0.exe`, `uninst.exe`); not committed |

## 提交约定 · Commit convention

提交信息统一使用「类型: 中文 / English」的形式。
Commit messages follow the `type: 中文 / English` form.
