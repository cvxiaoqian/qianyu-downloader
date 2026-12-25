# -*- coding: utf-8 -*-
"""千羽下载器 安装 / 卸载程序（单文件，无需外部依赖）

用法：
  setup.exe                 正常双击 = 安装向导
  uninst.exe                = 卸载程序（安装时被放进安装目录）
  任意 exe 加 --uninstall    = 强制以卸载模式启动
"""
import os
import sys
import shutil
import subprocess
import threading
import time
import zipfile
import winreg
import tkinter as tk
from tkinter import filedialog

APP_NAME = "千羽下载器"
APP_VER = "3.2"
APP_EXE = "千羽下载器.exe"
PUBLISHER = "Qianyu Studio"
UNINST_NAME = "卸载 千羽下载器.exe"
REG_ROOT = winreg.HKEY_CURRENT_USER
REG_UNINST = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\QianyuDownloader"
PROGID = "Qianyu.Torrent"
NO_WIN = 0x08000000
DETACHED = 0x00000008

BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.argv[0])))
PAYLOAD_ZIP = os.path.join(BASE, "payload.zip")
UNINST_SRC = os.path.join(BASE, "uninst.exe")
SELF = os.path.abspath(sys.argv[0])

BG = "#ffffff"
SIDE = "#f5f6f8"
TEXT = "#1f2329"
SUB = "#646a73"
LINE = "#e5e6eb"
BLUE = "#3370ff"
BLUE_H = "#245bdb"


def default_dir():
    for i, a in enumerate(sys.argv):
        if a == "--dir" and i + 1 < len(sys.argv):
            return os.path.abspath(sys.argv[i + 1])
        if a.startswith("--dir="):
            return os.path.abspath(a.split("=", 1)[1])
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Programs", APP_NAME)


def run(cmd, **kw):
    try:
        return subprocess.run(cmd, creationflags=NO_WIN, capture_output=True, **kw)
    except Exception:
        return None


def kill_app():
    for p in (APP_EXE, "aria2c.exe", "amuled.exe"):
        run(["taskkill", "/F", "/IM", p])
    time.sleep(0.8)


def shortcuts_dir():
    ps = ("[Environment]::GetFolderPath('Desktop');"
          "[Environment]::GetFolderPath('Programs')")
    r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps])
    lines = []
    if r and r.stdout:
        lines = [l.strip() for l in r.stdout.decode("gbk", "replace").splitlines() if l.strip()]
    desk = lines[0] if len(lines) > 0 else os.path.join(os.path.expanduser("~"), "Desktop")
    menu = lines[1] if len(lines) > 1 else os.path.join(os.path.expanduser("~"),
                                                       "AppData", "Roaming",
                                                       "Microsoft", "Windows",
                                                       "Start Menu", "Programs")
    return desk, os.path.join(menu, APP_NAME)


def make_lnk(lnk, target, workdir, icon):
    ps = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
        "$s.TargetPath='%s';$s.WorkingDirectory='%s';$s.IconLocation='%s,0';"
        "$s.Description='%s';$s.Save()"
    ) % (lnk, target, workdir, icon, APP_NAME)
    r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps])
    return os.path.exists(lnk)


def remove_lnk(path):
    try:
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def reg_write_uninstall(install_dir, size_kb, uninst_path):
    icon = os.path.join(install_dir, APP_EXE)
    with winreg.CreateKeyEx(REG_ROOT, REG_UNINST, 0, winreg.KEY_WRITE) as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, APP_VER)
        winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, icon + ",0")
        winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, install_dir)
        winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ, '"%s"' % uninst_path)
        winreg.SetValueEx(k, "QuietUninstallString", 0, winreg.REG_SZ,
                          '"%s" --silent' % uninst_path)
        winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, int(max(1, size_kb)))
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "InstallDate", 0, winreg.REG_SZ, time.strftime("%Y%m%d"))


def reg_read(key, name, default=""):
    try:
        with winreg.OpenKey(REG_ROOT, key, 0, winreg.KEY_READ) as k:
            v, _ = winreg.QueryValueEx(k, name)
            return v
    except Exception:
        return default


def reg_del_tree(path):
    try:
        winreg.DeleteKey(REG_ROOT, path)
        return True
    except Exception:
        return False


def reg_del_tree_recursive(path):
    try:
        with winreg.OpenKey(REG_ROOT, path, 0, winreg.KEY_ALL_ACCESS) as k:
            subs = []
            i = 0
            while True:
                try:
                    subs.append(winreg.EnumKey(k, i))
                except OSError:
                    break
                i += 1
        for s in subs:
            reg_del_tree_recursive(path + "\\" + s)
    except Exception:
        pass
    reg_del_tree(path)


def dir_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except Exception:
                pass
    return total


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%.1f %s" % (n, unit) if unit != "B" else "%d B" % n
        n /= 1024.0
    return "%.1f GB" % n


CSS_BTN = dict(bd=0, relief="flat", cursor="hand2")


class Btn(tk.Canvas):
    """扁平按钮（安装器也不是系统灰按钮）"""

    def __init__(self, master, text, cmd, kind="primary", width=112, height=34):
        self.kind = kind
        self.width, self.height = width, height
        bg = BG if kind == "ghost" else (BLUE if kind == "primary" else "white")
        super().__init__(master, width=width, height=height, bg=master["bg"],
                         highlightthickness=0, cursor="hand2")
        self.cmd = cmd
        self.text = text
        self.enabled = True
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", lambda e: self.draw(True))
        self.bind("<Leave>", lambda e: self.draw(False))
        self.draw(False)

    def draw(self, hover):
        self.delete("all")
        if self.kind == "primary":
            fill = BLUE_H if hover else BLUE
            self.create_rectangle(0, 0, self.width, self.height, fill=fill, outline="")
            fg = "white"
        elif self.kind == "ghost":
            self.create_rectangle(0, 0, self.width, self.height, fill=BG, outline="")
            fg = BLUE if hover else SUB
        else:
            self.create_rectangle(0.5, 0.5, self.width - 0.5, self.height - 0.5,
                                  fill="#f2f3f5" if hover else "white", outline=LINE)
            fg = TEXT
        if not self.enabled:
            fg = "#c0c4cc"
        self.create_text(self.width / 2, self.height / 2, text=self.text, fill=fg,
                         font=("Microsoft YaHei UI", 9))

    def _click(self, _e):
        try:
            import time as _t
            open(os.path.join(os.environ.get("TEMP", "."), "qy_ui.log"), "a",
                 encoding="utf-8").write("%s click %s\n" % (
                     _t.strftime("%H:%M:%S"), self.text))
        except Exception:
            pass
        if self.enabled and self.cmd:
            self.cmd()

    def set_text(self, t):
        self.text = t
        self.draw(False)


class Check(tk.Canvas):
    def __init__(self, master, text, var, width=260):
        self.var = var
        super().__init__(master, width=width, height=24, bg=master["bg"],
                         highlightthickness=0, cursor="hand2")
        self.text = text
        self.bind("<Button-1>", self._toggle)
        self.bind("<Enter>", lambda e: self.draw(True))
        self.bind("<Leave>", lambda e: self.draw(False))
        self.draw(False)

    def _toggle(self, _e):
        self.var.set(not self.var.get())
        self.draw(False)

    def draw(self, hover):
        self.delete("all")
        x, y = 2, 4
        on = bool(self.var.get())
        self.create_rectangle(x, y, x + 15, y + 15, outline=BLUE if on else "#c9cdd4",
                              width=1, fill=BLUE if on else "white")
        if on:
            self.create_line(x + 3.5, y + 8, x + 6.5, y + 11.5, x + 11.5, y + 4.5,
                             fill="white", width=1.8, capstyle="round", joinstyle="round")
        self.create_text(x + 24, y + 7.5, text=self.text, anchor="w",
                         fill=TEXT if not hover else BLUE,
                         font=("Microsoft YaHei UI", 9))


class Bar(tk.Canvas):
    def __init__(self, master, width=520, height=6):
        super().__init__(master, width=width, height=height, bg=BG, highlightthickness=0)
        self.w, self.h = width, height
        self.pct = 0.0
        self.draw()

    def set(self, pct):
        self.pct = max(0.0, min(1.0, pct))
        self.draw()

    def draw(self):
        self.delete("all")
        self.create_rectangle(0, 0, self.w, self.h, fill="#eef0f3", outline="")
        if self.pct > 0:
            self.create_rectangle(0, 0, max(2, self.w * self.pct), self.h,
                                  fill=BLUE, outline="")


class Setup(tk.Tk):
    def __init__(self, uninstall_mode=False):
        super().__init__()
        self.uninstall_mode = uninstall_mode
        self.title(("卸载 " if uninstall_mode else "安装 ") + APP_NAME)
        try:
            self.iconbitmap(os.path.join(BASE, "app.ico"))
        except Exception:
            pass
        self.W = 600 if uninstall_mode else 640
        self.geometry("%dx%d" % (self.W, 360 if uninstall_mode else 430))
        self.resizable(False, False)
        self.configure(bg=BG)
        self.msg = tk.StringVar(value="")
        self.pct = 0.0
        self.busy = False
        self.done_ok = False
        self.page = None
        if uninstall_mode:
            self.inst_dir = reg_read(REG_UNINST, "InstallLocation", "") or self._guess_dir()
            self.build_uninstall()
        else:
            self.inst_dir = ""
            self.build_welcome()

    # ---------- 通用小部件 ----------
    def header(self, title, sub):
        top = tk.Frame(self, bg=BG, height=86)
        top.pack(fill="x")
        top.pack_propagate(False)
        tk.Label(top, text=APP_NAME, bg=BG, fg=TEXT,
                 font=("Microsoft YaHei UI", 15, "bold")).place(x=32, y=18)
        tk.Label(top, text=title, bg=BG, fg=BLUE,
                 font=("Microsoft YaHei UI", 9)).place(x=32, y=50)
        tk.Label(top, text=sub, bg=BG, fg=SUB,
                 font=("Microsoft YaHei UI", 8)).place(x=32, y=68)
        tk.Frame(self, bg=LINE, height=1).pack(fill="x")

    def footer(self, buttons):
        bar = tk.Frame(self, bg=BG, height=58)
        bar.pack(side="bottom", fill="x")
        bar.pack_propagate(False)
        tk.Frame(bar, bg=LINE, height=1).pack(side="top", fill="x")
        x = self.W - 24
        self._btns = []
        for text, cmd, kind, w in reversed(buttons):
            b = Btn(bar, text, cmd, kind=kind, width=w)
            b.place(x=x - w, y=12)
            x -= w + 10
            self._btns.append(b)
        return bar

    # ---------- 安装：欢迎页 ----------
    def build_welcome(self):
        self.clear()
        self.header("安装向导", "开源内核 · HTTP / FTP / BT / 磁力 / eD2k")
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="安装到", bg=BG, fg=TEXT,
                 font=("Microsoft YaHei UI", 9, "bold")).place(x=32, y=18)
        self.dir_var = tk.StringVar(value=default_dir())
        box = tk.Frame(body, bg=SIDE)
        box.place(x=32, y=42, width=500, height=34)
        entry = tk.Entry(box, textvariable=self.dir_var, bd=0, relief="flat",
                         bg=SIDE, fg=TEXT, insertbackground=TEXT,
                         font=("Microsoft YaHei UI", 9))
        entry.pack(fill="both", expand=True, padx=11, pady=9)
        entry.icursor("end")
        Btn(body, "浏览…", self.pick_dir, kind="plain", width=64, height=30).place(
            x=544, y=44)
        tk.Label(body, text="建议安装到不含权限限制的目录；安装在 Program Files 需要管理员权限。",
                 bg=BG, fg=SUB, font=("Microsoft YaHei UI", 8)).place(x=32, y=80)

        self.v_desk = tk.BooleanVar(value=True)
        self.v_menu = tk.BooleanVar(value=True)
        self.v_run = tk.BooleanVar(value=True)
        Check(body, "创建桌面快捷方式", self.v_desk, width=420).place(x=32, y=112)
        Check(body, "在开始菜单创建程序组", self.v_menu, width=420).place(x=32, y=140)
        Check(body, "安装完成后立即运行", self.v_run, width=420).place(x=32, y=168)

        tip = ("安装内容：主程序、BT 引擎 aria2c、开源 eD2k 引擎 aMule 3.2.0（GPL）、\n"
               "羽毛图标、使用说明。不会修改你的下载文件，也不会安装任何第三方全家桶。")
        tk.Label(body, text=tip, bg=SIDE, fg=SUB, justify="left", anchor="w",
                 font=("Microsoft YaHei UI", 8)).place(x=32, y=204, width=576, height=56)
        tk.Label(body, text="占用约 104 MB（含 eD2k 引擎）", bg=BG, fg=SUB,
                 font=("Microsoft YaHei UI", 8)).place(x=32, y=268)

        self.footer([("立即安装", self.do_install, "primary", 112),
                     ("取消", self.destroy, "plain", 84)])

    def pick_dir(self):
        p = filedialog.askdirectory(title="选择安装目录",
                                    initialdir=os.path.dirname(self.dir_var.get()))
        if p:
            self.dir_var.set(os.path.join(p, APP_NAME) if os.path.basename(p) != APP_NAME else p)

    # ---------- 安装：进度页 ----------
    def build_progress(self, title, sub):
        self.clear()
        self.header(title, sub)
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        self.bar = Bar(body, 576, 8)
        self.bar.place(x=32, y=120)
        self.lbl_msg = tk.Label(body, textvariable=self.msg, bg=BG, fg=SUB,
                                font=("Microsoft YaHei UI", 9), anchor="w")
        self.lbl_msg.place(x=32, y=140, width=576)
        self.lbl_pct = tk.Label(body, text="0%", bg=BG, fg=TEXT,
                                font=("Microsoft YaHei UI", 9, "bold"))
        self.lbl_pct.place(x=32, y=92)
        tk.Label(body, text="", bg=BG).pack()

    def refresh_progress(self):
        try:
            self.bar.set(self.pct)
            self.lbl_pct.configure(text="%d%%" % int(self.pct * 100))
        except Exception:
            pass
        if self.busy:
            self.after(120, self.refresh_progress)

    def build_done(self, ok, text):
        self.clear()
        self.header("安装完成" if ok else "安装未完成", "")
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="✔" if ok else "!", bg=BG, fg=BLUE if ok else "#f53f3f",
                 font=("Microsoft YaHei UI", 26, "bold")).place(x=32, y=36)
        tk.Label(body, text=text, bg=BG, fg=TEXT, justify="left", anchor="w",
                 font=("Microsoft YaHei UI", 9)).place(x=78, y=44, width=520)
        if ok:
            tk.Label(body, text="安装位置：" + self.inst_dir, bg=BG, fg=SUB, anchor="w",
                     font=("Microsoft YaHei UI", 8)).place(x=78, y=120, width=520)
            tk.Label(body, text="可在「设置 → 应用 → 已安装的应用」里找到卸载入口。",
                     bg=BG, fg=SUB, anchor="w",
                     font=("Microsoft YaHei UI", 8)).place(x=78, y=142)
        self.footer([("关闭", self.destroy, "primary", 96)] if not ok else
                    [("完成", self._finish, "primary", 96),
                     ("打开安装目录", self._open_dir, "plain", 120)])

    def _open_dir(self):
        try:
            os.startfile(self.inst_dir)
        except Exception:
            pass

    def _finish(self):
        if getattr(self, "v_run", None) and self.v_run.get():
            try:
                subprocess.Popen([os.path.join(self.inst_dir, APP_EXE)],
                                 cwd=self.inst_dir, creationflags=DETACHED)
            except Exception:
                pass
        self.destroy()

    # ---------- 安装流程 ----------
    def do_install(self):
        target = self.dir_var.get().strip().strip('"')
        if not target:
            return
        if len(target) <= 3 or os.path.abspath(target) in (os.path.abspath(os.environ.get("SystemRoot", "C:\\Windows")),):
            self.msg.set("这个目录不能安装，请换一个。")
            return
        self.inst_dir = os.path.abspath(target)
        if not os.path.exists(PAYLOAD_ZIP):
            self.build_done(False, "安装包损坏：缺少 payload.zip。")
            return
        self.busy = True
        self.build_progress("正在安装", "请不要关闭这个窗口")
        self.refresh_progress()
        threading.Thread(target=self._install_worker, daemon=True).start()

    def _install_worker(self):
        try:
            self.msg.set("关闭正在运行的千羽下载器…")
            kill_app()
            os.makedirs(self.inst_dir, exist_ok=True)
            self.msg.set("释放程序文件…")
            self.pct = 0.02
            with zipfile.ZipFile(PAYLOAD_ZIP) as z:
                names = z.infolist()
                total = len(names) or 1
                for i, item in enumerate(names):
                    z.extract(item, self.inst_dir)
                    if i % 12 == 0:
                        self.pct = 0.02 + 0.86 * (i / float(total))
                        self.msg.set("释放程序文件… %d/%d" % (i + 1, total))
            self.msg.set("写入卸载程序…")
            self.pct = 0.9
            if os.path.exists(UNINST_SRC):
                dst = os.path.join(self.inst_dir, UNINST_NAME)
                shutil.copy2(UNINST_SRC, dst)
                try:
                    os.remove(os.path.join(self.inst_dir, "uninst.exe"))
                except Exception:
                    pass
            self.msg.set("创建快捷方式…")
            self.pct = 0.93
            desk, menu = shortcuts_dir()
            exe = os.path.join(self.inst_dir, APP_EXE)
            icon = os.path.join(self.inst_dir, "app.ico")
            if self.v_desk.get():
                make_lnk(os.path.join(desk, APP_NAME + ".lnk"), exe, self.inst_dir, icon)
            if self.v_menu.get():
                os.makedirs(menu, exist_ok=True)
                make_lnk(os.path.join(menu, APP_NAME + ".lnk"), exe, self.inst_dir, icon)
                make_lnk(os.path.join(menu, "卸载 " + APP_NAME + ".lnk"),
                         os.path.join(self.inst_dir, UNINST_NAME), self.inst_dir, icon)
            self.msg.set("登记卸载信息…")
            self.pct = 0.97
            size_kb = dir_size(self.inst_dir) / 1024.0
            reg_write_uninstall(self.inst_dir, size_kb, os.path.join(self.inst_dir, UNINST_NAME))
            self.pct = 1.0
            self.msg.set("安装完成")
            self.busy = False
            self.after(300, lambda: self.build_done(
                True, "%s %s 已安装完成。\n桌面与开始菜单快捷方式已就绪。" % (APP_NAME, APP_VER)))
        except Exception as e:
            self.busy = False
            self.after(200, lambda: self.build_done(False, "安装失败：%s" % e))

    # ---------- 卸载 ----------
    def _guess_dir(self):
        for p in (default_dir(), os.path.join(os.environ.get("ProgramFiles", "C:\\Program Files"), APP_NAME)):
            if os.path.exists(os.path.join(p, APP_EXE)):
                return p
        return default_dir()

    def build_uninstall(self):
        self.clear()
        self.header("卸载", "程序文件、快捷方式与注册表项都会被清理")
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        exists = os.path.isdir(self.inst_dir)
        size = dir_size(self.inst_dir) if exists else 0
        tk.Label(body, text="安装位置", bg=BG, fg=SUB,
                 font=("Microsoft YaHei UI", 8)).place(x=32, y=16)
        tk.Label(body, text=self.inst_dir if exists else "（未找到安装目录）",
                 bg=BG, fg=TEXT, font=("Microsoft YaHei UI", 9)).place(x=32, y=34)
        tk.Label(body, text="占用空间：%s" % human(size), bg=BG, fg=SUB,
                 font=("Microsoft YaHei UI", 8)).place(x=32, y=58)
        self.v_data = tk.BooleanVar(value=False)
        Check(body, "同时删除用户配置与下载记录（含 eD2k 引擎数据）", self.v_data,
              width=470).place(x=32, y=92)
        tk.Label(body, text="默认保留：设置、任务列表、aMule 引擎配置与未完成的分片。\n"
                            "已下载完成的文件永远不会被删除。",
                 bg=SIDE, fg=SUB, justify="left", anchor="w",
                 font=("Microsoft YaHei UI", 8)).place(x=44, y=124, width=524, height=54)
        self.footer([("卸载", self.do_uninstall, "primary", 96),
                     ("取消", self.destroy, "plain", 84)])

    def do_uninstall(self):
        self.busy = True
        self.build_progress("正在卸载", "正在关闭程序并清理文件")
        self.refresh_progress()
        threading.Thread(target=self._uninstall_worker, daemon=True).start()

    def _uninstall_worker(self):
        try:
            self.msg.set("关闭正在运行的程序…")
            kill_app()
            self.pct = 0.2
            desk, menu = shortcuts_dir()
            self.msg.set("删除快捷方式…")
            remove_lnk(os.path.join(desk, APP_NAME + ".lnk"))
            remove_lnk(menu)
            self.pct = 0.35
            self.msg.set("清理注册表…")
            reg_del_tree_recursive(REG_UNINST)
            reg_del_tree_recursive("Software\\Classes\\" + PROGID)
            for k in (r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.torrent\UserChoice",
                      r"Software\Classes\magnet\UserChoice"):
                try:
                    if "Qianyu" in str(reg_read(k, "ProgId", "")):
                        reg_del_tree(k)
                except Exception:
                    pass
            try:
                with winreg.OpenKey(REG_ROOT, r"Software\Classes\magnet\shell\open\command",
                                    0, winreg.KEY_ALL_ACCESS) as k:
                    if "Qianyu" in str(winreg.QueryValueEx(k, "")[0]):
                        reg_del_tree(r"Software\Classes\magnet\shell\open\command")
            except Exception:
                pass
            self.pct = 0.5
            if self.v_data.get():
                self.msg.set("删除用户配置…")
                for p in (os.path.join(os.environ.get("APPDATA", ""), "QianyuDownloader"),
                          os.path.join(os.environ.get("LOCALAPPDATA", ""), "QianyuDownloader")):
                    if p and os.path.isdir(p):
                        shutil.rmtree(p, ignore_errors=True)
            self.pct = 0.65
            self.msg.set("删除程序文件…")
            target = os.path.abspath(self.inst_dir)
            removed = 0
            if os.path.isdir(target):
                for name in os.listdir(target):
                    p = os.path.join(target, name)
                    if os.path.abspath(p) == SELF:
                        continue
                    try:
                        if os.path.isdir(p):
                            shutil.rmtree(p, ignore_errors=True)
                        else:
                            os.remove(p)
                        removed += 1
                    except Exception:
                        pass
            self.pct = 0.9
            self.msg.set("收尾…")
            # 让批处理在本进程退出后删掉残留目录与自身（VBS 隐藏窗口启动，避免随父进程被回收）
            bat = os.path.join(os.environ.get("TEMP", "."), "qianyu_uninst_%d.bat" % os.getpid())
            vbs = os.path.join(os.environ.get("TEMP", "."), "qianyu_uninst_%d.vbs" % os.getpid())
            with open(bat, "w", encoding="gbk") as f:
                f.write("@echo off\r\n")
                f.write("set /a n=0\r\n")
                f.write(":wait\r\n")
                f.write('del /f /q "%s" 2>nul\r\n' % SELF)
                f.write('if exist "%s" (\r\n' % SELF)
                f.write("  set /a n+=1\r\n")
                f.write("  if %n% gtr 240 exit /b\r\n")
                f.write("  ping 127.0.0.1 -n 3 >nul\r\n")
                f.write("  goto wait\r\n")
                f.write(")\r\n")
                f.write('rmdir /s /q "%s" 2>nul\r\n' % target)
                f.write('del /f /q "%s" 2>nul\r\n' % vbs)
                f.write('del /f /q "%~f0" 2>nul\r\n')
            with open(vbs, "w", encoding="gbk") as f:
                f.write('CreateObject("WScript.Shell").Run "cmd /c ""%s""", 0, False\r\n' % bat)
            os.startfile(vbs)
            self.pct = 1.0
            self.busy = False
            self.after(300, self._uninst_done)
        except Exception as e:
            self.busy = False
            self.after(200, lambda: self._uninst_done("卸载过程出现问题：%s" % e))

    def _uninst_done(self, err=""):
        self.clear()
        self.header("卸载完成" if not err else "卸载未完成", "")
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="✔" if not err else "!", bg=BG, fg=BLUE if not err else "#f53f3f",
                 font=("Microsoft YaHei UI", 24, "bold")).place(x=32, y=30)
        tk.Label(body, text=err or "%s 已从这台电脑上移除。" % APP_NAME, bg=BG, fg=TEXT, anchor="w",
                 justify="left", font=("Microsoft YaHei UI", 9)).place(x=74, y=38, width=470)
        if not err:
            tk.Label(body, text="窗口将在 2 秒后自动关闭，随后删除残留目录。",
                     bg=BG, fg=SUB, font=("Microsoft YaHei UI", 8)).place(x=74, y=96)
        self.footer([("关闭", self.destroy, "primary", 96)])
        if not err:
            # 自动关窗退出，清理批处理才能删掉安装目录里的卸载程序本体
            self.after(2000, self.destroy)

    # ---------- 工具 ----------
    def clear(self):
        for w in self.winfo_children():
            w.destroy()


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    uninstall = ("--uninstall" in sys.argv) or \
        os.path.basename(sys.argv[0]).lower().startswith("uninst") or \
        "卸载" in os.path.basename(sys.argv[0])
    app = Setup(uninstall_mode=uninstall)
    app.mainloop()


if __name__ == "__main__":
    main()
