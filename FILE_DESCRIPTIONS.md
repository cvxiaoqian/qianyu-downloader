# 文件说明（中 / EN）· File descriptions (zh-CN / en)

| 路径 / Path | 中文说明 | English description |
|---|---|---|
| `dlx.py` | 主程序源码（约 4000 行）：Tkinter 自绘界面、主题系统、HTTP/FTP 多线程分片下载、BT/磁力（aria2c）、eD2k（aMule）、剪贴板识别、系统关联、任务存档 | Main application source (~4,000 lines): custom Tkinter UI, theme system, multi-threaded HTTP/FTP downloading, BitTorrent/magnet via aria2c, eD2k via aMule, clipboard detection, system association, task persistence |
| `installer.py` | 安装 / 卸载程序源码：解包 payload、写注册表卸载项、建桌面与开始菜单快捷方式、静默自删除 | Installer / uninstaller source: unpacks the payload, writes the uninstall registry entry, creates desktop & Start-menu shortcuts, silent self-deletion |
| `千羽下载器.exe` | 打包后的免安装主程序（PyInstaller onefile），双击即用 | Packaged portable executable (PyInstaller onefile), ready to run |
| `aria2c.exe` | 开源 BT / 磁力下载引擎（外部二进制，随程序分发） | Open-source BitTorrent / magnet engine (external binary, shipped with the app) |
| `app.ico` | 程序图标（羽毛，透明底），用于 exe、任务栏、快捷方式 | Application icon (feather, transparent background) used by the exe, taskbar and shortcuts |
| `logo.png` | 界面左上角品牌图标（深色版） | Brand logo at the top-left of the UI (dark variant) |
| `logo_light.png` | 品牌图标浅色版，供深色主题使用 | Light variant of the brand logo for dark themes |
| `char.png` | 左下角人物立绘（透明底），显示在总速度上方 | Character illustration (transparent PNG) shown above the total-speed block |
| `bg_list.png` | 粉色主题壁纸母图（2600×1500，含 20% 淡化与底部渐隐），供最大化窗口分区裁切 | Pink-theme wallpaper master (2600×1500, 20% faded, bottom fade) for per-region cropping when maximized |
| `bg_win.png` | 粉色主题壁纸近尺寸图（1400×807），普通窗口用它拼贴以避免裁切错位 | Near-size pink wallpaper (1400×807) used for normal windows so tiled regions are never clipped |
| `thumb_pink.png` | 设置页「粉色」主题卡的缩略图 | Thumbnail for the “Pink” theme card in Settings |
| `使用说明.txt` | 面向用户的中文说明书：界面、支持的下载类型、操作方式、设置项、常见问题 | Chinese end-user guide: UI, supported link types, usage, settings, FAQ |
| `README.md` | 项目主页说明，中英双语 | Project home page in Chinese and English |
| `FILE_DESCRIPTIONS.md` | 本文件：每个文件的中英文用途说明 | This file: bilingual purpose description for every file |
| `.gitignore` | Git 忽略规则：运行数据、备份、构建产物 | Git ignore rules: runtime data, backups, build output |
| `amule/`（未入库 / not committed） | 开源 eD2k 引擎 aMule 3.2.0 Windows x64 便携版，保持 `amule-portable-x64\bin\` 结构 | Open-source eD2k engine aMule 3.2.0 Windows x64 portable, keeping the `amule-portable-x64\bin\` layout |
| `安装包/`（未入库 / not committed） | 安装程序与卸载程序产物（约 78 MB），走 Releases 分发 | Installer / uninstaller output (~78 MB), distributed via Releases |
| `data/`（不入库 / ignored） | 运行数据：`config.json`、`tasks.json`、`inbox.json`、`crash.log` | Runtime data: `config.json`, `tasks.json`, `inbox.json`, `crash.log` |

## 提交约定 · Commit convention

提交信息统一使用「类型: 中文 / English」形式。
Commit messages follow the `type: 中文 / English` form.
