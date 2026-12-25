# -*- coding: utf-8 -*-
"""
千羽下载器 2.0 —— 多线程分片下载 / 断点续传 / 任务管理
纯 Python 标准库（Tkinter 界面 + urllib 下载引擎），无需联网装依赖。
"""
import io
import os
import re
import sys
import json
import time
import shutil
import socket
import subprocess
import threading
import traceback
import ctypes
import random
import urllib.request
import urllib.error
from urllib.parse import urlparse, unquote, quote

APP_NAME = "千羽下载器"
VERSION = "3.0"


def base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = base_dir()
DATA_DIR = os.path.join(BASE_DIR, "data")
CFG_PATH = os.path.join(DATA_DIR, "config.json")
TASKS_PATH = os.path.join(DATA_DIR, "tasks.json")
ICON_PATH = os.path.join(DATA_DIR, "blank.ico")
SOUND_PATH = os.path.join(BASE_DIR, "done.mp3")


def play_done_sound():
    """下载完成提示音：优先播放 done.mp3（这首歌前 2 秒），失败退回系统提示音"""
    try:
        if not CFG_CACHE.get("sound", True):
            return
    except Exception:
        pass
    try:
        if os.path.exists(SOUND_PATH):
            winmm = ctypes.WinDLL("winmm")
            mci = winmm.mciSendStringW
            alias = "qydone%d" % random.randint(1000, 999999)
            if mci('open "%s" type mpegvideo alias %s' % (SOUND_PATH, alias),
                   None, 0, None) == 0:
                mci("play %s" % alias, None, 0, None)
                threading.Timer(3.2, lambda: mci("close %s" % alias,
                                                 None, 0, None)).start()
                return
    except Exception:
        pass
    try:
        import winsound
        winsound.MessageBeep(0x00000040)
    except Exception:
        pass

LOGO_PATH = os.path.join(BASE_DIR, "logo.png")

GREEN = "#12b76a"
RED = "#f04438"
ORANGE = "#f79009"

# ---------------- 三套整体配色（白 / 黑 / 暖） ----------------
THEMES = {
    "light": {
        "NAME": "白色",
        "PAGE": "#ffffff",
        "SIDE": "#f7f8fa",
        "SIDE_SEL": "#e8efff",
        "CARD": "#ffffff",
        "CARD2": "#f2f4f8",
        "HOVER": "#eef0f5",
        "LINE": "#e8eaf0",
        "TEXT": "#1c2027",
        "SUB": "#8a91a3",
        "MUTED": "#aab1c0",
        "ENTRY": "#ffffff",
        "BORDER": "#dfe3ea",
        "EMPTY": "#d3d8e3",
        "ICON": "#5b6472",
        "CHECK_TEXT": "#3c4350",
        "ACCENT": "#3d7eff",
        "LOGO": "logo.png",
    },
    "dark": {
        "NAME": "黑色",
        "PAGE": "#15171c",
        "SIDE": "#1a1d23",
        "SIDE_SEL": "#24314a",
        "CARD": "#1c1f26",
        "CARD2": "#23272f",
        "HOVER": "#262b34",
        "LINE": "#2a2f38",
        "TEXT": "#e9ecf2",
        "SUB": "#97a0ae",
        "MUTED": "#6b7482",
        "ENTRY": "#22262d",
        "BORDER": "#333a45",
        "EMPTY": "#454c58",
        "ICON": "#8b95a4",
        "CHECK_TEXT": "#cfd6e0",
        "ACCENT": "#5b8cff",
        "LOGO": "logo_light.png",
    },
    "warm": {
        "NAME": "暖色",
        "PAGE": "#fdf9f3",
        "SIDE": "#f8f0e4",
        "SIDE_SEL": "#f4e4d1",
        "CARD": "#fffdfa",
        "CARD2": "#f7eee2",
        "HOVER": "#f4ebdd",
        "LINE": "#ece0cf",
        "TEXT": "#453427",
        "SUB": "#9c8771",
        "MUTED": "#bda88f",
        "ENTRY": "#fffdfa",
        "BORDER": "#e4d5c0",
        "EMPTY": "#e0cdb4",
        "ICON": "#8a735c",
        "CHECK_TEXT": "#5b4634",
        "ACCENT": "#c8793f",
        "LOGO": "logo.png",
    },
    "pink": {
        "NAME": "粉色",
        "PAGE": "#fff7fa",
        "SIDE": "#fdeaf2",
        "SIDE_SEL": "#fbd6e6",
        "CARD": "#ffffff",
        "CARD2": "#fdeff5",
        "HOVER": "#fbe6ef",
        "LINE": "#f7dbe7",
        "TEXT": "#4a2735",
        "SUB": "#a3768a",
        "MUTED": "#c9a3b3",
        "ENTRY": "#ffffff",
        "BORDER": "#f2d3e0",
        "EMPTY": "#f0cadb",
        "ICON": "#b5677f",
        "CHECK_TEXT": "#6b3f52",
        "ACCENT": "#ff5f95",
        "LOGO": "logo.png",
    },
}
THEME_KEYS = ["light", "dark", "warm", "pink"]
THEME = {"accent": "#3d7eff", "name": "light"}

# 运行时配色（apply_theme 会整体覆写）
PAGE = SIDE = SIDE_SEL = CARD = CARD2 = HOVER = LINE = "#ffffff"
TEXT = SUB = MUTED = ENTRY = BORDER = EMPTY = ICON = CHECK_TEXT = "#000000"
LOGO_NAME = "logo.png"


class _NoopPanel(object):
    # 占位空态容器：不占像素，只把显示/隐藏事件转给壁纸文字
    def __init__(self, on_show=None, on_hide=None):
        self._on_show = on_show
        self._on_hide = on_hide

    def pack(self, *a, **k):
        if self._on_show is not None:
            try:
                self._on_show()
            except Exception:
                pass

    def pack_forget(self, *a, **k):
        if self._on_hide is not None:
            try:
                self._on_hide()
            except Exception:
                pass

    def destroy(self):
        pass


class _CvText(object):
    # 画布文字代理：外部仍可按原样 .configure(text=...)
    def __init__(self, cv, tag, text="", redraw=None):
        self.cv = cv
        self.tag = tag
        self._text = text
        self._redraw = redraw

    def configure(self, **kw):
        if "text" in kw:
            self._text = kw.get("text")
        try:
            if self.cv.find_withtag(self.tag):
                self.cv.itemconfigure(self.tag, text=self._text)
        except Exception:
            pass
        if self._redraw is not None:
            try:
                self._redraw()
            except Exception:
                pass

    config = configure


class _CanvasCaption(object):
    """把 configure(text=...) 转发成画布文字，文字直接画在壁纸上"""

    def __init__(self, fn):
        self._fn = fn

    def configure(self, **kw):
        try:
            self._fn(kw.get("text", ""))
        except Exception:
            pass

    config = configure


def apply_theme(name):
    """切换整体配色：把主题变量写进模块全局，界面重建后即生效"""
    key = name if name in THEMES else "light"
    t = THEMES[key]
    g = globals()
    for k, v in t.items():
        if k.isupper():
            g[k] = v
    g["LOGO_NAME"] = t["LOGO"]
    THEME["name"] = key
    THEME["accent"] = t["ACCENT"]
    return key

DEFAULT_CFG = {
    "dir": r"E:\下载",
    "conns": 16,
    "max_active": 3,
    "limit": 0,           # KB/s，0 = 不限速
    "clip": True,         # 剪贴板监控
    "proxy": "",          # 例如 http://127.0.0.1:7890，空 = 直连/系统代理
    "theme": "light",     # 整体配色：light 白色 / dark 黑色 / warm 暖色
    "accent": "#3d7eff",
    "sound": True,        # 下载完成提示音
    "bt_port": 0,         # BT 监听端口，0 = 自动
    "takeover": False,    # 接管 magnet: 系统关联
    "cats": {},           # 各分类是否接管（剪贴板）
    "types": {},          # 用户自定义扩展名
    "proto": {"http": True, "bt": True, "magnet": True, "emule": True},
    "ed2k_auto": True,    # eD2k 链接加入后自动交给内置 aMule 引擎下载
}

# 剪贴板接管 / 文件类型分类
TYPE_DEF = [
    ("视频", "mp4 mkv avi mov flv wmv ts m2ts rmvb webm mpg mpeg m4v 3gp vob rm asf f4v"),
    ("软件", "exe msi msix apk ipa dmg pkg deb rpm appimage bat cmd jar appx"),
    ("文档", "pdf doc docx xls xlsx ppt pptx txt md epub mobi azw3 csv json xml html htm"),
    ("音频", "mp3 flac wav aac m4a ogg wma ape opus mid"),
    ("图片", "jpg jpeg png gif bmp webp tif tiff psd ai raw heic svg ico"),
    ("压缩包", "zip rar 7z tar gz bz2 xz iso cab tgz zst lz4"),
    ("其他", ""),
]
TYPE_CATS = [c for c, _ in TYPE_DEF]


def default_types():
    return {c: exts.split() for c, exts in TYPE_DEF}


def ext_cat_table(cfg):
    """扩展名 -> 分类 的映射（含用户自定义）"""
    table = {}
    types = default_types()
    for c, exts in (cfg.get("types") or {}).items():
        if isinstance(exts, list):
            types[c] = [str(x).lower().lstrip(".") for x in exts if str(x).strip()]
    for c, exts in types.items():
        for e in exts:
            table[str(e).lower()] = c
    return table


def classify(url, name=""):
    """按扩展名判断文件分类，未知归「其他」"""
    n = (name or urlparse(url).path or "").lower()
    n = n.split("?")[0]
    base = os.path.basename(n)
    if "." in base:
        return ext_cat_table(CFG_CACHE).get(base.rsplit(".", 1)[1], "其他")
    return "其他"


def merge_cfg(raw):
    cfg = dict(DEFAULT_CFG)
    for k, v in (raw or {}).items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            d = dict(cfg[k])
            d.update(v)
            cfg[k] = d
        else:
            cfg[k] = v
    if not raw or not raw.get("mig_emule"):
        # 旧版本曾强制关闭 eMule，这里一次性重新启用
        p = dict(cfg.get("proto") or {})
        p["emule"] = True
        cfg["proto"] = p
        cfg["mig_emule"] = True
    if not raw or not raw.get("mig_ed2k_auto"):
        # 换成内置 aMule 引擎后：加入即自动开始（引擎无窗口，不会弹任何程序）
        cfg["ed2k_auto"] = True
        cfg["mig_ed2k_auto"] = True
    return cfg


def _bdecode(data, i=0):
    """极简 bencode 解码（只用来读 .torrent 的 info.name）"""
    c = data[i:i + 1]
    if c == b"d":
        i += 1
        out = {}
        while data[i:i + 1] not in (b"e", b""):
            k, i = _bdecode(data, i)
            out[k], i = _bdecode(data, i)
        return out, i + 1
    if c == b"l":
        i += 1
        out = []
        while data[i:i + 1] not in (b"e", b""):
            v, i = _bdecode(data, i)
            out.append(v)
        return out, i + 1
    if c == b"i":
        j = data.index(b"e", i)
        return int(data[i + 1:j]), j + 1
    j = data.index(b":", i)
    n = int(data[i:j])
    return data[j + 1:j + 1 + n], j + 1 + n


def torrent_name(path):
    """读 .torrent 内部 info.name（读不到就返回空串）"""
    try:
        with open(path, "rb") as f:
            raw = f.read(8 * 1024 * 1024)
        d, _ = _bdecode(raw, 0)
        info = d.get(b"info") or {}
        nm = info.get(b"name") or b""
        if isinstance(nm, bytes):
            nm = nm.decode("utf-8", "replace")
        return str(nm).strip()
    except Exception:
        return ""


def link_kind(url):
    """链接类型：magnet / torrent / ed2k / ftp / http / bad"""
    u = (url or "").strip()
    low = u.lower()
    if low.startswith("magnet:"):
        return "magnet"
    if low.startswith("ed2k://"):
        return "ed2k"
    if low.startswith("thunder://"):
        return "thunder"
    if low.startswith("ftp://"):
        return "ftp"
    if low.startswith(("http://", "https://")):
        p = urlparse(u).path.lower()
        return "torrent" if p.endswith(".torrent") else "http"
    # 本地种子文件（工具栏导入 / 拖入 / 双击关联 传进来的都是本地路径）
    if low.endswith(".torrent") and (os.path.isabs(u) or os.path.exists(u)
                                     or "\\" in u or "/" in u):
        return "torrent"
    return "bad"


CFG_CACHE = {}

PLACEHOLDER = "粘贴下载链接（支持 http/https/ftp/磁力/种子），回车开始下载"


def accent():
    return THEME.get("accent") or "#3d7eff"


def shade(k=0.84, color=None):
    h = (color or accent()).lstrip("#")
    if len(h) != 6:
        return accent()
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return "#%02x%02x%02x" % (max(0, int(r * k)), max(0, int(g * k)),
                              max(0, int(b * k)))


def tint(color=None, k=0.12):
    """把主题色和白色混合，得到浅底色"""
    h = (color or accent()).lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    r = int(r * k + 255 * (1 - k))
    g = int(g * k + 255 * (1 - k))
    b = int(b * k + 255 * (1 - k))
    return "#%02x%02x%02x" % (r, g, b)


# ---------------- 工具函数 ----------------
def human_size(n):
    try:
        n = float(n)
    except Exception:
        return "0 B"
    if n <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while n >= 1024 and i < 4:
        n /= 1024.0
        i += 1
    return ("%d %s" % (int(n), units[i])) if i == 0 else ("%.1f %s" % (n, units[i]))


def human_time(sec):
    if not sec or sec <= 0:
        return "--:--:--"
    sec = int(sec)
    if sec > 86400:
        return "%d 天" % (sec // 86400)
    return "%02d:%02d:%02d" % (sec // 3600, sec % 3600 // 60, sec % 60)


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", s or "").strip().strip(".")
    return (s[:170] or "download")


def guess_name(url, cd=""):
    if cd:
        m = re.search(r"filename\*=UTF-8''([^;]+)", cd, re.I)
        if m:
            return safe_name(unquote(m.group(1)))
        m = re.search(r'filename="?([^";]+)"?', cd, re.I)
        if m:
            return safe_name(unquote(m.group(1)))
    if url.lower().startswith("ed2k:"):
        # ed2k://|file|文件名|大小|哈希|/  或  ed2k://|file|文件名|大小|哈希|h=..|/
        parts = url.split("|")
        if len(parts) > 2 and parts[2].strip():
            return safe_name(unquote(parts[2]))
    path = urlparse(url).path
    name = unquote(os.path.basename(path)) or "index.html"
    return safe_name(name)


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    # 多个线程可能同时写同一个文件，给临时文件加唯一后缀，避免互相删除导致
    # os.replace 找不到 .tmp（旧版 crash.log 里那串 WinError 2 就是这个原因）
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = "%s.%d.%d.tmp" % (path, os.getpid(), threading.get_ident())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        for i in range(8):
            try:
                os.replace(tmp, path)
                return
            except (PermissionError, FileNotFoundError, OSError):
                if i == 7:
                    raise
                time.sleep(0.05)
    except Exception:
        _log_exc("save_json")
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass


def _log_exc(tag):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(os.path.join(DATA_DIR, "crash.log"), "a", encoding="utf-8") as f:
            f.write("[%s] %s\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), tag,
                                       traceback.format_exc()))
    except Exception:
        pass


UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
CHUNK = 128 * 1024


# ---------------- 代理 ----------------
_OPENER = None


def set_proxy(proxy):
    """空字符串 = 用系统/环境代理；否则固定用给定代理"""
    global _OPENER
    p = (proxy or "").strip()
    if not p:
        _OPENER = None
        return
    if "://" not in p:
        p = "http://" + p
    _OPENER = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": p, "https": p}))


def open_url(req, timeout=20):
    if _OPENER is None:
        return urllib.request.urlopen(req, timeout=timeout)
    return _OPENER.open(req, timeout=timeout)


def mirror_url(url):
    """huggingface.co 链接自动给出国内镜像地址（hf-mirror）"""
    try:
        p = urlparse(url)
        host = (p.hostname or "").lower()
    except Exception:
        return ""
    if host in ("huggingface.co", "www.huggingface.co", "hf.co"):
        q = ("?" + p.query) if p.query else ""
        return "https://hf-mirror.com" + p.path + q
    return ""


TORRENT_PROGID = "Qianyu.Torrent"


def _app_cmd():
    """注册用的命令行模板；打包后指向 exe，源码模式优先指向同目录已打包的 exe"""
    if getattr(sys, "frozen", False):
        exe = sys.executable or ""
    else:
        cand = os.path.join(BASE_DIR, APP_NAME + ".exe")
        exe = cand if os.path.exists(cand) else ""
    return ('"%s" "%%1"' % exe) if exe else ""


def _reg_write(root, path, values):
    import winreg
    winreg.CreateKey(winreg.HKEY_CURRENT_USER, path)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0,
                        winreg.KEY_SET_VALUE) as k:
        for name, val in values:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)


def _reg_read(root, path, name=""):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except Exception:
        return None


def _reg_del(path):
    import winreg
    for sub in (path + r"\shell\open\command", path + r"\shell\open",
                path + r"\shell", path):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
        except Exception:
            pass


def register_magnet_handler(on, prev=None):
    """magnet: 与 .torrent 系统关联（只写 HKCU，可随时取消，取消时还原原关联）

    prev: {"torrent": 原来的 .torrent 默认值 或 None}，用于取消时还原
    """
    if sys.platform != "win32":
        return False, "仅 Windows 支持", (prev or {})
    prev = dict(prev or {})
    try:
        cmd = _app_cmd()
        if not cmd:
            return False, "源码模式无法注册（请用打包后的 exe）", prev
        if not on:
            _reg_del(r"Software\Classes\magnet")
            _reg_del(r"Software\Classes\Qianyu.Torrent")
            old = prev.get("torrent")
            if old:
                _reg_write(None, r"Software\Classes\.torrent", [("", old)])
            else:
                try:
                    import winreg
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER,
                                     r"Software\Classes\.torrent")
                except Exception:
                    pass
            prev["torrent"] = None
            return True, "", prev

        # magnet:
        _reg_write(None, r"Software\Classes\magnet",
                   [("", "URL:磁力链接"), ("URL Protocol", "")])
        _reg_write(None, r"Software\Classes\magnet\shell\open\command", [("", cmd)])
        # .torrent（先备份原来的默认值，取消时可还原）
        if "torrent" not in prev:
            prev["torrent"] = _reg_read(None, r"Software\Classes\.torrent", "")
        _reg_write(None, r"Software\Classes\Qianyu.Torrent",
                   [("", "千羽下载器种子文件")])
        _reg_write(None, r"Software\Classes\Qianyu.Torrent" + r"\shell\open\command",
                   [("", cmd)])
        _reg_write(None, r"Software\Classes\.torrent",
                   [("", TORRENT_PROGID), ("Content Type", "application/x-bittorrent")])
        return True, "", prev
    except Exception as e:
        return False, str(e), prev


# ---------------- eMule / eD2k：内置开源引擎 aMule（GPL-2.0，headless，无窗口） ----------------
AMULE_BIN = os.path.join(BASE_DIR, "amule", "amule-portable-x64", "bin")
# aMule 的 Windows 版不认中文路径，引擎自己的目录一律用纯英文
AMULE_CFG = os.path.join(os.environ.get("APPDATA") or BASE_DIR,
                         "QianyuDownloader", "amule")
AMULE_TEMP = os.path.join(AMULE_CFG, "Temp")
AMULE_INCOMING = os.path.join(AMULE_CFG, "Incoming")
AMULE_NAME = "aMule 3.2.0"
AMULE_PASS = "qianyu2026"
AMULE_MD5 = "e14caf837766240172ef233aaf951643"
AMULE_EC_PORT = 4712
_amule_proc = [None]


def amule_exe(name):
    p = os.path.join(AMULE_BIN, name)
    return p if os.path.exists(p) else ""


def amule_available():
    return bool(amule_exe("amuled.exe")) and bool(amule_exe("amulecmd.exe"))


def _amule_decode(data):
    if not data:
        return ""
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("utf-8", "replace")


def _port_open(host, port, timeout=0.6):
    try:
        s = socket.create_connection((host, port), timeout)
        s.close()
        return True
    except Exception:
        return False


def _ini_patch(text, section, key, value):
    """在 ini 文本里设置 [section] 的 key=value：有则替换，无则插入"""
    lines = text.splitlines()
    sec_re = re.compile(r"^\s*\[(.+?)\]\s*$")
    cur = None
    start = None
    end = len(lines)
    for i, ln in enumerate(lines):
        m = sec_re.match(ln)
        if not m:
            continue
        if cur == section and end == len(lines):
            end = i
            break
        cur = m.group(1)
        if cur == section:
            start = i
    if start is None:
        lines += ["", "[%s]" % section, "%s=%s" % (key, value)]
        return "\n".join(lines) + "\n"
    pat = re.compile(r"^\s*" + re.escape(key) + r"\s*=")
    for i in range(start + 1, end):
        if pat.match(lines[i]):
            lines[i] = "%s=%s" % (key, value)
            return "\n".join(lines) + "\n"
    lines.insert(end, "%s=%s" % (key, value))
    return "\n".join(lines) + "\n"


def _amule_conf_edit(pairs):
    """改 amule.conf（保留原文件编码：aMule 在中文系统上写的是 GBK）"""
    path = os.path.join(AMULE_CFG, "amule.conf")
    if not os.path.exists(path):
        return False
    raw = open(path, "rb").read()
    enc = "utf-8"
    try:
        text = raw.decode("utf-8")
    except Exception:
        enc = "gbk"
        text = raw.decode("gbk", "replace")
    for section, key, value in pairs:
        text = _ini_patch(text, section, key, value)
    try:
        open(path, "wb").write(text.encode(enc, "replace"))
        return True
    except Exception:
        return False


def amule_first_run():
    """首次运行：先让 amuled 生成默认配置（它会自行退出），随后打开 EC"""
    exe = amule_exe("amuled.exe")
    if not exe:
        return False
    try:
        os.makedirs(AMULE_CFG, exist_ok=True)
    except Exception:
        pass
    try:
        subprocess.run([exe, "-c", AMULE_CFG, "-o", "--log-file",
                        os.path.join(AMULE_CFG, "logfile")],
                       cwd=AMULE_BIN, creationflags=0x08000000,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=60)
    except Exception:
        pass
    return os.path.exists(os.path.join(AMULE_CFG, "amule.conf"))


def amule_sync_dirs(folder=""):
    """把 EC 开关与引擎自用的目录写进配置（目录必须是纯英文，中文由本程序搬运）"""
    pairs = [("ExternalConnect", "AcceptExternalConnections", "1"),
             ("ExternalConnect", "ECAddress", "127.0.0.1"),
             ("ExternalConnect", "ECPort", str(AMULE_EC_PORT)),
             ("ExternalConnect", "ECPassword", AMULE_MD5),
             ("ExternalConnect", "UseSrcSeeds", "1"),
             ("eMule", "TempDir", AMULE_TEMP.replace("\\", "/")),
             ("eMule", "IncomingDir", AMULE_INCOMING.replace("\\", "/")),
             ("eMule", "ConnectToKad", "1"),
             ("eMule", "ConnectToED2K", "1"),
             ("eMule", "Autoconnect", "1")]
    for d in (AMULE_TEMP, AMULE_INCOMING):
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            pass
    return _amule_conf_edit(pairs)


def amule_engine_up(folder="", wait=30):
    """确保内置引擎在跑；返回 (ok, 说明)"""
    if not amule_available():
        return False, "缺少内置引擎文件（amule\\amule-portable-x64\\bin），请保留完整程序目录"
    if _port_open("127.0.0.1", AMULE_EC_PORT):
        return True, "运行中"
    try:
        os.makedirs(AMULE_CFG, exist_ok=True)
    except Exception:
        pass
    if not os.path.exists(os.path.join(AMULE_CFG, "amule.conf")):
        if not amule_first_run():
            return False, "内置引擎初始化失败（无法生成配置）"
    amule_sync_dirs(folder)
    exe = amule_exe("amuled.exe")
    try:
        _amule_proc[0] = subprocess.Popen(
            [exe, "-c", AMULE_CFG, "-o", "--log-file",
             os.path.join(AMULE_CFG, "logfile")],
            cwd=AMULE_BIN, creationflags=0x08000000,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    except Exception as e:
        return False, "启动内置引擎失败：%s" % e
    for _ in range(int(wait * 2)):
        if _port_open("127.0.0.1", AMULE_EC_PORT):
            time.sleep(1.2)
            return True, "已启动"
        time.sleep(0.5)
    return False, "内置引擎启动超时（EC 端口 %d 未就绪）" % AMULE_EC_PORT


def amule_cmd(cmd, timeout=25):
    """执行一条 amulecmd 命令；返回 (已连上引擎, 输出文本)"""
    exe = amule_exe("amulecmd.exe")
    if not exe:
        return False, "缺少 amulecmd.exe"
    try:
        r = subprocess.run([exe, "-P", AMULE_PASS, "-c", cmd], cwd=AMULE_BIN,
                           creationflags=0x08000000, capture_output=True,
                           timeout=timeout)
    except Exception as e:
        return False, "调用 amulecmd 失败：%s" % e
    out = _amule_decode(r.stdout) + _amule_decode(r.stderr)
    return ("Connection established" in out), out


def ed2k_hash(link):
    parts = (link or "").split("|")
    return parts[4].strip().upper() if len(parts) > 4 else ""


def ed2k_size(link):
    parts = (link or "").split("|")
    try:
        return int(parts[3])
    except Exception:
        return 0


def amule_add(link, timeout=25):
    """把 ed2k 链接真正加进内置引擎的下载队列"""
    ok, out = amule_cmd("Add " + link, timeout)
    if not ok:
        last = (out.strip().splitlines() or ["无法连接内置引擎"])[-1]
        return False, "无法连接内置引擎：%s" % last.strip(" >\t")
    if re.search(r"success", out, re.I):
        return True, "已加入内置 aMule 引擎下载队列"
    if re.search(r"already on list|already in", out, re.I):
        return True, "该文件已在引擎下载队列中"
    last = (out.strip().splitlines() or ["加入失败"])[-1]
    return False, "引擎拒绝该链接：%s" % last.strip(" >\t")


def amule_list(timeout=25):
    """读回引擎里的下载队列；连不上返回 None"""
    ok, out = amule_cmd("Show DL", timeout)
    if not ok:
        return None
    items = []
    cur = None
    for raw in out.splitlines():
        line = raw.rstrip("\r")
        m = re.match(r"\s*>\s*([0-9A-Fa-f]{32})\s*\t(.*)$", line)
        if m:
            cur = {"hash": m.group(1).upper(), "name": m.group(2).strip(),
                   "pct": 0.0, "status": "", "speed": 0.0}
            items.append(cur)
            continue
        if cur is not None and re.match(r"\s*>\s*\t", line):
            joined = line.replace("\t", "  ")
            pm = re.search(r"\[\s*([\d.]+)\s*%\]", joined)
            if pm:
                try:
                    cur["pct"] = float(pm.group(1))
                except Exception:
                    pass
            for st in ("Completed", "Completing", "Downloading", "Hashing",
                       "Paused", "Stopped", "Waiting", "Error"):
                if re.search(st, joined, re.I):
                    cur["status"] = st
                    break
            sm = re.search(r"([\d.]+)\s*(KiB/s|MiB/s|KB/s|MB/s|bytes/sec)",
                           joined, re.I)
            if sm:
                v = float(sm.group(1))
                u = sm.group(2).lower()
                if u.startswith("mi"):
                    v *= 1024.0 * 1024.0
                elif u == "bytes/sec":
                    v = v
                else:
                    v *= 1024.0
                cur["speed"] = v
    return items


def amule_action(action, hash_):
    ok, out = amule_cmd("%s %s" % (action, hash_))
    return (ok and re.search(r"success", out, re.I) is not None), out


# ---------------- 单实例（互斥体 + 收件箱文件，不依赖本地回环） ----------------
INBOX_PATH = os.path.join(DATA_DIR, "inbox.json")


def take_single_instance():
    """已有实例在跑就返回 False；同时把命令行参数写进收件箱供主实例读取"""
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        h = ctypes.windll.kernel32.CreateMutexW(None, False, "QianyuDownloader_3_Single")
        if not h:
            return True
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            _push_inbox([a for a in sys.argv[1:] if not a.startswith("--")])
            return False
        globals()["_MUTEX_HANDLE"] = h
        return True
    except Exception:
        return True


def _push_inbox(args):
    if not args:
        return
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        old = []
        try:
            with open(INBOX_PATH, "r", encoding="utf-8") as f:
                old = json.load(f) or []
        except Exception:
            old = []
        with open(INBOX_PATH, "w", encoding="utf-8") as f:
            json.dump(old + [a for a in args if isinstance(a, str)], f)
    except Exception:
        _log_exc("inbox_write")


def _pop_inbox():
    try:
        if not os.path.exists(INBOX_PATH):
            return []
        with open(INBOX_PATH, "r", encoding="utf-8") as f:
            data = json.load(f) or []
        os.remove(INBOX_PATH)
        return [a for a in data if isinstance(a, str)]
    except Exception:
        return []


# ---------------- 自绘顶栏：去掉系统标题栏 ----------------
def native_hwnd(window):
    """Tk 的窗口是子窗口，带边框的是它的父窗口"""
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        hwnd = window.winfo_id()
        parent = user32.GetParent(wintypes.HWND(hwnd))
        return int(parent) if parent else int(hwnd)
    except Exception:
        return 0


def native_drag(root):
    """交给 Windows 自己拖动窗口（不再逐帧改 geometry），避免拖动时黑边/重影"""
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        # 只有左键仍按着才交给系统，否则系统会进入“跟随光标”的空拖拽状态
        if not (user32.GetAsyncKeyState(0x01) & 0x8000):
            return False
        hwnd = native_hwnd(root)
        if not hwnd:
            return False
        user32.ReleaseCapture()
        # WM_NCLBUTTONDOWN + HTCAPTION：由系统接管拖动，窗口整体平移，不会出现黑边/重影
        user32.PostMessageW(wintypes.HWND(hwnd), 0x00A1,
                            wintypes.WPARAM(2), wintypes.LPARAM(0))
        return True
    except Exception:
        _log_exc("native-drag")
        return False


def apply_frameless(root):
    """去掉系统标题栏与标题文字，保留可缩放边框，按钮交给自绘顶栏"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        GWL_STYLE, GWL_EXSTYLE = -16, -20
        WS_CAPTION = 0x00C00000
        WS_THICKFRAME = 0x00040000
        WS_EX_APPWINDOW = 0x00040000
        hwnd = native_hwnd(root)
        if not hwnd:
            return
        h = wintypes.HWND(hwnd)
        style = user32.GetWindowLongW(h, GWL_STYLE)
        style = (style & ~WS_CAPTION) | WS_THICKFRAME
        user32.SetWindowLongW(h, GWL_STYLE, style)
        ex = user32.GetWindowLongW(h, GWL_EXSTYLE)
        user32.SetWindowLongW(h, GWL_EXSTYLE, ex | WS_EX_APPWINDOW)
        SWP = 0x0001 | 0x0002 | 0x0004 | 0x0020  # NOSIZE|NOMOVE|NOZORDER|FRAMECHANGED
        user32.SetWindowPos(h, 0, 0, 0, 0, 0, SWP)
    except Exception:
        _log_exc("frameless")


def win_minimize(root):
    try:
        import ctypes
        ctypes.windll.user32.ShowWindow(native_hwnd(root), 6)  # SW_MINIMIZE
    except Exception:
        pass


def win_toggle_max(root):
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = native_hwnd(root)
        user32.ShowWindow(hwnd, 9 if user32.IsZoomed(hwnd) else 3)  # RESTORE / MAXIMIZE
    except Exception:
        pass


def win_is_max(root):
    try:
        import ctypes
        return bool(ctypes.windll.user32.IsZoomed(native_hwnd(root)))
    except Exception:
        return False


def draw_icon(cv, name, cx, cy, color, s=16):
    """统一尺寸的矢量小图标（线条绘制，避免字体字形宽窄不一）"""
    h = s / 2.0
    w = 1.6
    if name == "download":
        cv.create_line(cx, cy - h, cx, cy + h - 3, fill=color, width=1.8,
                       capstyle="round")
        cv.create_line(cx - h + 1.5, cy + 0.5, cx, cy + h - 2, cx + h - 1.5,
                       cy + 0.5, fill=color, width=1.8, capstyle="round",
                       joinstyle="round")
        cv.create_line(cx - h + 1, cy + h, cx + h - 1, cy + h, fill=color,
                       width=1.8, capstyle="round")
    elif name == "gear":
        r = h - 3
        cv.create_oval(cx - r, cy - r, cx + r, cy + r, outline=color, width=w)
        cv.create_oval(cx - 2, cy - 2, cx + 2, cy + 2, outline=color, width=w)
        import math
        for i in range(8):
            a = i * math.pi / 4.0
            cv.create_line(cx + math.cos(a) * (r - 0.5), cy + math.sin(a) * (r - 0.5),
                           cx + math.cos(a) * (r + 2.4), cy + math.sin(a) * (r + 2.4),
                           fill=color, width=w, capstyle="round")
    elif name == "general":
        r = h - 2
        cv.create_oval(cx - r, cy - r, cx + r, cy + r, outline=color, width=w)
        cv.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill=color, outline=color)
    elif name == "emule":
        r = h - 3
        cv.create_rectangle(cx - r, cy - r + 1, cx + r, cy + r - 1, outline=color,
                            width=w)
        cv.create_line(cx - r, cy + r - 1, cx - r, cy + r + 2, fill=color, width=w)
        cv.create_line(cx + r, cy + r - 1, cx + r, cy + r + 2, fill=color, width=w)
        cv.create_line(cx - r, cy, cx + r, cy, fill=color, width=w)
    else:
        cv.create_oval(cx - h + 2, cy - h + 2, cx + h - 2, cy + h - 2,
                       outline=color, width=w)


# ---------------- 标题栏图标（置空） ----------------
def blank_ico_bytes(size=32):
    import struct
    px = b"\x00\x00\x00\x00" * (size * size)
    mask_row = ((size + 31) // 32) * 4
    mask = b"\xff" * (mask_row * size)
    hdr = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0,
                      len(px) + len(mask), 0, 0, 0, 0)
    img = hdr + px + mask
    entry = struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(img), 22)
    return struct.pack("<HHH", 0, 1, 1) + entry + img


def set_blank_window_icon(root):
    """标题栏左侧图标置空，任务栏仍显示品牌图标（大图标 = 闪电 logo）"""
    if sys.platform != "win32":
        return
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(ICON_PATH, "wb") as f:
            f.write(blank_ico_bytes())
        root.iconbitmap(default=ICON_PATH)
        root.iconbitmap(ICON_PATH)
    except Exception:
        pass
    apply_taskbar_icon(root)


def exe_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return BASE_DIR


def big_icon_path():
    for p in (os.path.join(exe_dir(), "app.ico"), os.path.join(BASE_DIR, "app.ico")):
        if os.path.exists(p):
            return p
    return ""


def apply_taskbar_icon(root):
    """WM_SETICON：大图标 = 羽毛 logo（任务栏/Alt-Tab），小图标 = 透明（标题栏）"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        IMAGE_ICON, LR_LOADFROMFILE = 1, 0x00000010
        WM_SETICON, ICON_SMALL, ICON_BIG = 0x0080, 0, 1
        hwnd = root.winfo_id()
        # Tk 的窗口是子窗口，真正被系统装饰的是父窗口
        try:
            parent = user32.GetParent(wintypes.HWND(hwnd))
        except Exception:
            parent = 0
        wins = [w for w in (hwnd, parent) if w]
        # Tk 会额外建几个隐藏的 TkTopLevel（剪贴板、菜单等），
        # 任务栏实际取的是可见那个窗口的图标，所以把本进程所有 TkTopLevel 都设一遍
        try:
            pid = kernel32.GetCurrentProcessId()
            CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def _each(h, l):
                p = wintypes.DWORD()
                user32.GetWindowThreadProcessId(h, ctypes.byref(p))
                if p.value == pid:
                    buf = ctypes.create_unicode_buffer(64)
                    user32.GetClassNameW(h, buf, 64)
                    if buf.value == "TkTopLevel":
                        wins.append(int(h))
                return True

            user32.EnumWindows(CB(_each), 0)
        except Exception:
            pass
        big = big_icon_path()
        small = ICON_PATH if os.path.exists(ICON_PATH) else ""
        sz_big = user32.GetSystemMetrics(11) or 32
        sz_small = user32.GetSystemMetrics(49) or 16
        hbig = (user32.LoadImageW(None, big, IMAGE_ICON, sz_big, sz_big, LR_LOADFROMFILE)
                if big else 0)
        hsmall = None
        if small:
            hsmall = user32.LoadImageW(None, small, IMAGE_ICON, sz_small, sz_small,
                                       LR_LOADFROMFILE)
        for w in wins:
            if hbig:
                user32.SendMessageW(wintypes.HWND(w), WM_SETICON, ICON_BIG, hbig)
            if hsmall:
                user32.SendMessageW(wintypes.HWND(w), WM_SETICON, ICON_SMALL, hsmall)
    except Exception:
        _log_exc("seticon")


# ---------------- 限速 ----------------
class TokenBucket(object):
    def __init__(self, rate):
        self.rate = max(0, int(rate or 0))
        self.tokens = float(self.rate)
        self.last = time.time()
        self.lock = threading.Lock()

    def set_rate(self, rate):
        with self.lock:
            self.rate = max(0, int(rate or 0))
            self.tokens = float(self.rate)

    def consume(self, n):
        if self.rate <= 0:
            return
        with self.lock:
            while True:
                now = time.time()
                self.tokens = min(float(self.rate),
                                  self.tokens + (now - self.last) * self.rate)
                self.last = now
                if self.tokens >= n:
                    self.tokens -= n
                    return
                wait = (n - self.tokens) / self.rate
                time.sleep(min(max(wait, 0.005), 0.5))


# ---------------- 探测文件信息 ----------------
def probe(url, timeout=20):
    """返回 (总大小, 是否支持分片, 建议文件名, 错误信息)
    总大小 = 0 且错误为空表示服务器没给 Content-Length（未知大小，只能单流下载）"""
    hdr = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity"}
    last = ""
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=dict(hdr, Range="bytes=0-0"))
            with open_url(req, timeout=timeout) as r:
                code = r.getcode() or 200
                cd = r.headers.get("Content-Disposition", "") or ""
                name = guess_name(url, cd)
                cl = r.headers.get("Content-Length")
                cl = int(cl) if cl else None
                if code == 206:
                    cr = r.headers.get("Content-Range", "") or ""
                    m = re.search(r"/(\d+)", cr)
                    total = int(m.group(1)) if m else 0
                    if total > 0:
                        return total, True, name, ""
                    if cl and cl > 0:
                        return cl, False, name, ""
                    return 0, False, name, ""
                if cl == 0:
                    return 0, False, name, "服务器返回空内容（0 字节）"
                if cl is None:
                    return 0, False, name, ""
                return cl, False, name, ""
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 405, 416, 501):
                try:
                    req2 = urllib.request.Request(url, headers=hdr)
                    with open_url(req2, timeout=timeout) as r:
                        cd = r.headers.get("Content-Disposition", "") or ""
                        cl = r.headers.get("Content-Length")
                        cl = int(cl) if cl else None
                        name = guess_name(url, cd)
                        if cl == 0:
                            return 0, False, name, "服务器返回空内容（0 字节）"
                        if cl is None:
                            return 0, False, name, ""
                        return cl, False, name, ""
                except Exception as e2:
                    last = "HTTP %s · %s" % (e.code, e2)
            else:
                last = "HTTP %s（可能需要代理）" % e.code
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, e)
        if attempt == 0:
            time.sleep(1.2)
    return 0, False, guess_name(url), last


# ---------------- 下载任务 ----------------
class Task(object):
    def __init__(self, url, path, name, conns=16, total=0, segs=None,
                 limiter=None, status="waiting", error="", downloaded=0):
        self.url = url
        self.path = path
        self.name = name
        self.conns = max(1, min(int(conns or 1), 64))
        self.total = int(total or 0)
        self.segs = segs or []
        self.limiter = limiter
        self.status = status          # waiting running paused done error
        self.error = error or ""
        self.note = ""
        self.downloaded = int(downloaded or sum(s.get("pos", 0) for s in self.segs))
        self.speed = 0.0
        self.created = time.time()
        self.finished = None

        self.lock = threading.Lock()
        self._stop = threading.Event()
        self._gen = 0
        self._threads = []
        self._range_ok = False
        self._last_dl = self.downloaded
        self._last_t = time.time()

    # ---- 持久化 ----
    def to_dict(self):
        return {
            "url": self.url, "path": self.path, "name": self.name,
            "conns": self.conns, "total": self.total, "segs": self.segs,
            "status": self.status, "error": self.error,
            "downloaded": self.downloaded, "created": self.created,
            "finished": self.finished,
        }

    @staticmethod
    def from_dict(d, limiter=None):
        t = Task(d.get("url", ""), d.get("path", ""), d.get("name", ""),
                 d.get("conns", 16), d.get("total", 0), d.get("segs") or [],
                 limiter=limiter, status=d.get("status", "paused"),
                 error=d.get("error", ""), downloaded=d.get("downloaded", 0))
        t.created = d.get("created", time.time())
        t.finished = d.get("finished")
        return t

    # ---- 生命周期 ----
    def start(self):
        if self.status == "running":
            return
        self._gen += 1
        self._stop = threading.Event()
        self.error = ""
        self.status = "running"
        th = threading.Thread(target=self._run, args=(self._gen, self._stop), daemon=True)
        th.start()

    def pause(self):
        self._stop.set()
        self.speed = 0
        if self.status in ("running", "waiting"):
            self.status = "paused"

    def _init_segments(self, total):
        n = max(1, self.conns)
        part = max(4 * 1024 * 1024, int(total // (n * 4)) if total else 0)
        segs = []
        pos = 0
        while pos < total:
            end = min(pos + part - 1, total - 1)
            segs.append({"start": pos, "end": end, "pos": 0})
            pos = end + 1
        self.segs = segs

    def _prepare(self):
        """探测信息、分配分片；返回 (错误, 是否可用)"""
        if self.total > 0 and self.segs:
            self._range_ok = True
            return "", True
        cands = [self.url]
        m = mirror_url(self.url)
        if m and m != self.url:
            cands.append(m)
        total, rng, err, used = 0, False, "", self.url
        for u in cands:
            t_total, t_rng, t_name, t_err = probe(u)
            if t_total > 0:
                total, rng, err, used = t_total, t_rng, "", u
                if t_name and t_name not in ("download", "index.html"):
                    self.name = t_name
                    folder = os.path.dirname(self.path)
                    if folder:
                        self.path = os.path.join(folder, t_name)
                break
            total, rng, err = t_total, t_rng, t_err
        if used != self.url:
            self.url = used
            self.note = "已自动切换国内镜像 hf-mirror"
        if total > 0:
            self.total = total
            self._range_ok = bool(rng)
            if self._range_ok:
                self._init_segments(total)
            else:
                self.segs = [{"start": 0, "end": total - 1, "pos": 0}]
            return "", True
        if err:
            self.total = 0
            self.segs = []
            return err, False
        # 服务器没给大小：单流下载到 .part
        self.total = 0
        self._range_ok = False
        self.segs = [{"start": 0, "end": -1, "pos": 0}]
        return "", True

    def _run(self, gen, stop):
        try:
            folder = os.path.dirname(self.path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            err, ok = self._prepare()
            if not ok:
                self.status = "error"
                self.error = err or "无法获取文件信息"
                self.speed = 0
                return
            if self._gen != gen:
                return
            if self.total > 0:
                need = self.total
                if (not os.path.exists(self.path)) or os.path.getsize(self.path) != need:
                    with open(self.path, "wb") as f:
                        f.truncate(need)
            else:
                if not self.path.endswith(".part"):
                    self.path = self.path + ".part"
            if stop.is_set() or self._gen != gen:
                return
            self._threads = []
            self._queue = [i for i, s in enumerate(self.segs)
                           if s["end"] < 0 or s["start"] + s["pos"] <= s["end"]]
            self._qidx = 0
            nthread = max(1, min(self.conns, len(self._queue) or 1))
            for _ in range(nthread):
                th = threading.Thread(target=self._seg_worker, args=(gen, stop), daemon=True)
                th.start()
                self._threads.append(th)
            for th in self._threads:
                th.join()
            if self._gen != gen:
                return
            if stop.is_set():
                self.status = "paused"
                return
            done = all(s["start"] + s["pos"] > s["end"] for s in self.segs)
            if not done:
                self.status = "error"
                if not self.error:
                    self.error = "连接中断，文件未下载完整"
                self.speed = 0
                return
            try:
                sz = os.path.getsize(self.path)
            except Exception:
                sz = 0
            if sz <= 0:
                self.status = "error"
                self.error = "下载结果是 0 字节 —— 源站可能拦截、需要登录或需要代理"
                self._drop_empty()
                self.speed = 0
                return
            if self.total > 0 and sz != self.total:
                self.status = "error"
                self.error = "文件大小不符（%d / %d 字节）" % (sz, self.total)
                self.speed = 0
                return
            if self.total <= 0 and self.path.endswith(".part"):
                try:
                    os.replace(self.path, self.path[:-5])
                    self.path = self.path[:-5]
                except Exception:
                    pass
            self.status = "done"
            self.error = ""
            self.finished = time.time()
            self.downloaded = max(self.downloaded, sz)
            self.speed = 0
            play_done_sound()
        except Exception:
            self.status = "error"
            self.error = traceback.format_exc(limit=1).strip().splitlines()[-1]
            _log_exc("task")
        finally:
            if self.status != "done":
                self.speed = 0

    def _drop_empty(self):
        for p in (self.path, self.path + ".part"):
            try:
                if os.path.exists(p) and os.path.getsize(p) == 0:
                    os.remove(p)
            except Exception:
                pass

    def _next_part(self):
        with self.lock:
            while self._qidx < len(self._queue):
                i = self._queue[self._qidx]
                self._qidx += 1
                s = self.segs[i]
                if s["end"] < 0 or s["start"] + s["pos"] <= s["end"]:
                    return s
        return None

    def _seg_worker(self, gen, stop):
        while not stop.is_set() and self._gen == gen:
            seg = self._next_part()
            if seg is None:
                return
            self._fetch_part(seg, gen, stop)

    def _fetch_part(self, seg, gen, stop):
        attempts = 0
        while not stop.is_set() and self._gen == gen:
            start = seg["start"] + seg["pos"]
            end = seg["end"]
            if end >= 0 and start > end:
                return
            try:
                h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity"}
                if end >= 0:
                    h["Range"] = "bytes=%d-%d" % (start, end)
                req = urllib.request.Request(self.url, headers=h)
                with open_url(req, timeout=20) as resp:
                    code = resp.getcode()
                    if end >= 0 and code != 206 and start != 0:
                        self.error = "服务器不支持分片，请减少线程数"
                        return
                    f = open(self.path, "r+b" if os.path.exists(self.path) else "wb")
                    try:
                        f.seek(start if end >= 0 else 0)
                        while not stop.is_set() and self._gen == gen:
                            chunk = resp.read(CHUNK)
                            if not chunk:
                                break
                            f.write(chunk)
                            seg["pos"] += len(chunk)
                            with self.lock:
                                self.downloaded += len(chunk)
                            if self.limiter:
                                self.limiter.consume(len(chunk))
                        f.flush()
                    finally:
                        f.close()
                attempts = 0
                if end < 0:
                    return
                if seg["start"] + seg["pos"] > seg["end"]:
                    return
            except Exception as e:
                if stop.is_set() or self._gen != gen:
                    return
                attempts += 1
                self.error = "%s: %s" % (type(e).__name__, e)
                if attempts >= 4:
                    self.error = "重试 4 次仍失败 —— " + self.error
                    return
                time.sleep(min(attempts * 1.5, 6))

    # ---- 展示 ----
    @property
    def progress(self):
        if self.total <= 0:
            return 0.0
        return min(1.0, float(self.downloaded) / float(self.total))

    @property
    def eta(self):
        if self.speed > 0 and self.total > 0:
            return max(0, (self.total - self.downloaded) / self.speed)
        return None


# ---------------- aria2 引擎（BT / 磁力 / 种子） ----------------
ARIA_LINE = re.compile(
    r"\[#([0-9a-zA-Z]{6})\s+([\d.]+)([KMGTP]?i?B)/([\d.]+)([KMGTP]?i?B)"
    r"(?:\((\d+)%\))?(?:\s+CN:(\d+))?(?:\s+SE:[\d.]+\w*)?(?:\s+SD:[\d.]+\w*)?"
    r"(?:\s+DL:([\d.]+)([KMGTP]?i?B))?(?:\s+ETA:([^\]]+))?\]")


def aria_bytes(num, unit):
    mult = {"B": 1, "KiB": 1024, "MiB": 1024 ** 2, "GiB": 1024 ** 3,
            "TiB": 1024 ** 4}
    try:
        return int(float(num) * mult.get(unit or "B", 1))
    except Exception:
        return 0


class Aria2Cfg(object):
    """aria2 运行时配置；每个 BT 任务一个独立 aria2c 进程，进度从控制台输出解析"""

    def __init__(self):
        self.proxy = ""
        self.limit = 0
        self.bt_port = 0

    def exe(self):
        cands = [os.path.join(BASE_DIR, "aria2c.exe")]
        mp = getattr(sys, "_MEIPASS", "")
        if mp:
            cands.insert(0, os.path.join(mp, "aria2c.exe"))
        for p in cands:
            if os.path.exists(p):
                return p
        return ""

    def set_proxy(self, proxy):
        self.proxy = (proxy or "").strip()

    def set_limit(self, kbps):
        self.limit = max(0, int(kbps or 0))

    def stop(self):
        pass


ARIA = Aria2Cfg()


DEFAULT_TRACKERS = [
    "udp://tracker.openbittorrent.com:80/announce",
    "udp://tracker.opentrackr.org:1337/announce",
    "udp://open.stealth.si:80/announce",
    "udp://tracker.torrent.eu.org:451/announce",
    "udp://explodie.org:6969/announce",
    "http://tracker.opentrackr.org:1337/announce",
]


def boost_magnet(url):
    """磁力链接补几个常用 tracker，提升找节点成功率"""
    if not (url or "").lower().startswith("magnet:"):
        return url
    if url.count("tr=") >= 6:
        return url
    add = []
    for t in DEFAULT_TRACKERS:
        if t not in url and quote(t, safe="") not in url:
            add.append("&tr=" + quote(t, safe=""))
    return url + "".join(add)


def magnet_name(url):
    m = re.search(r"[?&]dn=([^&]+)", url or "")
    if m:
        try:
            return safe_name(unquote(m.group(1)))
        except Exception:
            return safe_name(m.group(1))
    m = re.search(r"btih:([0-9a-zA-Z]+)", url or "")
    return "磁力任务_" + (m.group(1)[:8] if m else str(int(time.time())))


class Ed2kTask(object):
    """eD2k（eMule）任务：由内置开源引擎 aMule 真正下载，界面显示真实进度"""
    kind = "ed2k"

    def __init__(self, url, folder, name, status="wait", total=0, downloaded=0):
        self.url = url
        self.src = url
        self.path = folder
        self.name = (name or "eD2k 任务")[:120]
        self.hash = ed2k_hash(url)
        self.conns = 1
        self.total = int(total or ed2k_size(url))
        self.downloaded = int(downloaded or 0)
        self.speed = 0.0
        self.segs = []
        self.limiter = None
        self.status = status
        self.error = ""
        self.engine = AMULE_NAME
        self.note = "等待开始"
        self.mode_label = "eD2k"
        self.cat = "eMule"
        self.created = time.time()
        self.finished = None
        self.file_path = ""
        self._last_dl = self.downloaded
        self._last_t = time.time()
        self._pct = 0.0

    @property
    def progress(self):
        if self.status == "done":
            return 1.0
        if self.total > 0:
            return max(0.0, min(0.999, float(self.downloaded) / self.total))
        return max(0.0, min(0.999, float(getattr(self, "_pct", 0.0)) / 100.0))

    @property
    def eta(self):
        if self.speed > 1024 and self.total > self.downloaded:
            return int((self.total - self.downloaded) / self.speed)
        return 0

    # ---- 持久化 ----
    def to_dict(self):
        return {"kind": "ed2k", "url": self.url, "path": self.path,
                "name": self.name, "status": self.status,
                "total": self.total, "downloaded": self.downloaded,
                "created": self.created, "finished": self.finished,
                "file_path": self.file_path}

    @staticmethod
    def from_dict(d, limiter=None):
        t = Ed2kTask(d.get("url", ""), d.get("path", ""), d.get("name", ""),
                     status=d.get("status", "wait"), total=d.get("total", 0),
                     downloaded=d.get("downloaded", 0))
        t.created = d.get("created", time.time())
        t.finished = d.get("finished")
        t.file_path = d.get("file_path", "") or ""
        return t

    # ---- 引擎操作 ----
    def start(self):
        """启动内置引擎并把链接交给它（会阻塞，调用方应放到线程里）"""
        if not self.hash:
            self.status, self.error = "error", "ed2k 链接格式不正确"
            self.note = self.error
            return False
        ok, msg = amule_engine_up(self.path)
        if not ok:
            self.status, self.error, self.note = "error", msg, msg
            return False
        ok2, msg2 = amule_add(self.url)
        if ok2:
            self.status, self.error = "running", ""
            self.note = "下载中"
            return True
        self.status, self.error, self.note = "error", msg2, msg2
        return False

    def pause(self):
        if self.status != "running":
            return
        if amule_action("Pause", self.hash)[0]:
            self.status = "paused"
            self.note = "已暂停"
            self.speed = 0.0

    def resume(self):
        if self.status != "paused":
            return
        if amule_action("Resume", self.hash)[0]:
            self.status = "running"
            self.note = "下载中"

    def purge(self):
        """删除任务：让引擎取消，并清掉已经下载的文件"""
        if self.hash:
            amule_action("Cancel", self.hash)
        for p in (getattr(self, "file_path", ""),
                  os.path.join(AMULE_INCOMING, self.name)):
            try:
                if p and os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass

    def _sync_size(self):
        """完成后按真实文件大小回填总大小，避免界面显示 0 B"""
        p = getattr(self, "file_path", "") or ""
        if not p or not os.path.exists(p):
            p = os.path.join(AMULE_INCOMING, self.name)
        try:
            if os.path.exists(p):
                sz = os.path.getsize(p)
                if sz > 0:
                    self.total = sz
                    self.downloaded = sz
                    self.file_path = p
        except Exception:
            pass

    def _finalize_file(self):
        """引擎把文件落在英文目录里，完成后搬回用户设置的下载目录"""
        src = os.path.join(AMULE_INCOMING, self.name)
        if not os.path.exists(src):
            try:
                cands = [os.path.join(AMULE_INCOMING, f)
                         for f in os.listdir(AMULE_INCOMING)]
                cands = [c for c in cands if os.path.isfile(c)]
                if not cands:
                    return
                src = max(cands, key=lambda p: os.path.getmtime(p))
            except Exception:
                return
        folder = self.path or DEFAULT_CFG["dir"]
        try:
            os.makedirs(folder, exist_ok=True)
        except Exception:
            pass
        dst = os.path.join(folder, os.path.basename(src))
        base, ext = os.path.splitext(dst)
        n = 1
        while os.path.exists(dst):
            dst = "%s(%d)%s" % (base, n, ext)
            n += 1
        try:
            shutil.move(src, dst)
            self.file_path = dst
        except Exception:
            self.file_path = src

    def apply(self, item):
        """用引擎回报的进度刷新本任务"""
        if not item:
            return
        st = (item.get("status") or "").lower()
        pct = float(item.get("pct") or 0.0)
        self._pct = pct
        spd = float(item.get("speed") or 0.0)
        if spd > 0:
            self.speed = spd
            self._spd_ts = time.time()
        elif time.time() - getattr(self, "_spd_ts", 0) > 8:
            self.speed = 0.0
        if self.total > 0:
            self.downloaded = max(self.downloaded, int(self.total * pct / 100.0))
        if st in ("completed", "completing"):
            if self.status != "done":
                play_done_sound()
                self._finalize_file()
            self.status = "done"
            self._sync_size()
            self.speed = 0.0
            self.finished = self.finished or time.time()
            self.note = "下载完成"
        elif st == "paused":
            self.status = "paused"
            self.note = "已暂停"
        elif st == "hashing":
            self.status = "running"
            self.note = "校验已下载的分片…"
        elif st == "downloading":
            self.status = "running"
            self.note = "下载中"
        elif st == "waiting":
            self.status = "running"
            self.note = "等待有效源，找到源后自动开始"


BT_TRACKERS = (
    "udp://tracker.opentrackr.org:1337/announce,udp://open.demonii.com:1337/announce,udp://open.stealth.si:80/announce,udp://tracker.torrent.eu.org:451/announce,udp://exodus.desync.com:6969/announce,udp://tracker.openbittorrent.com:6969/announce,http://tracker.openbittorrent.com:80/announce,udp://tracker.dler.org:6969/announce,udp://tracker.tiny-vps.com:6969/announce"
)


def kill_aria2(*matches):
    """结束残留的 aria2c 进程。
    不快的原因是：应用被强杀/重连时旧 aria2 还活着，两个进程抢同一批分片和
    同一个 .aria2 控制文件，结果就是速度长期 0、进度反复“校验”。
    不给 matches 时只清掉本程序目录下启动的 aria2（启动时的孤儿清理）。"""
    if os.name != "nt":
        return
    try:
        exe = (ARIA.exe() or "").lower()
        cond = []
        if exe:
            cond.append("($_.ExecutablePath -and "
                        "$_.ExecutablePath.ToLower() -eq '%s')" % exe)
        for m in matches:
            m = (m or "").strip()
            if m:
                cond.append('($_.CommandLine -like "*%s*")' % m.replace('"', ""))
        if not cond:
            return
        ps = ('$p = Get-CimInstance Win32_Process -Filter "Name=\'aria2c.exe\'"; '
              'if ($p) { $p | Where-Object { %s } | ForEach-Object { '
              'Stop-Process -Id $_.ProcessId -Force '
              '-ErrorAction SilentlyContinue } }' % " -or ".join(cond))
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                        "-Command", ps], capture_output=True, text=True,
                       timeout=25,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        pass


class BtTask(Task):
    """BT / 磁力 / 种子任务（内置 aria2 引擎下载）"""
    kind = "bt"

    def __init__(self, url, path, name, conns=16, total=0, limiter=None,
                 status="waiting", error="", downloaded=0, src=""):
        self.url = url
        self.src = src or url
        self.path = path
        self.name = name
        self.conns = max(1, min(int(conns or 16), 64))
        self.total = int(total or 0)
        self.segs = []
        self.limiter = limiter
        self.status = status
        self.error = error or ""
        self.note = "内置 aria2 引擎 · 获取种子信息"
        self.downloaded = int(downloaded or 0)
        self.speed = 0.0
        self.created = time.time()
        self.finished = None
        self.gid = ""
        self.mode_label = "BT"
        self.cat = "BT"
        self._gen = 0
        self._proc = None
        self._files = []
        self._multi = False
        self._last_dl = self.downloaded
        self._last_t = time.time()

    # ---- 持久化 ----
    def to_dict(self):
        return {"kind": "bt", "url": self.url, "src": self.src, "path": self.path,
                "name": self.name, "conns": self.conns, "total": self.total,
                "status": self.status, "error": self.error,
                "downloaded": self.downloaded, "created": self.created,
                "finished": self.finished}

    @staticmethod
    def from_dict(d, limiter=None):
        t = BtTask(d.get("url", ""), d.get("path", ""), d.get("name", ""),
                   d.get("conns", 16), d.get("total", 0), limiter=limiter,
                   status=d.get("status", "paused"), error=d.get("error", ""),
                   downloaded=d.get("downloaded", 0), src=d.get("src", ""))
        t.created = d.get("created", time.time())
        t.finished = d.get("finished")
        return t

    # ---- 生命周期 ----
    def start(self):
        if self.status == "running":
            return
        self._gen += 1
        self.error = ""
        self.status = "running"
        threading.Thread(target=self._run, args=(self._gen,), daemon=True).start()

    def pause(self):
        self._gen += 1
        p = getattr(self, "_proc", None)
        if p and p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass
        self.speed = 0
        if self.status in ("running", "waiting"):
            self.status = "paused"

    def purge(self):
        self.pause()
        folder = os.path.dirname(self.path) or BASE_DIR
        try:
            for fn in os.listdir(folder):
                if fn.endswith(".aria2"):
                    try:
                        os.remove(os.path.join(folder, fn))
                    except Exception:
                        pass
        except Exception:
            pass

    def _args(self, exe):
        args = [exe, boost_magnet(self.src),
                "--dir", self.path,
                "--continue=true", "--split=16",
                "--max-connection-per-server=16", "--min-split-size=4M",
                "--seed-time=0", "--bt-max-peers=128",
                "--enable-dht=true", "--enable-peer-exchange=true",
                "--follow-torrent=true", "--file-allocation=none",
                "--disk-cache=64M",
                "--auto-file-renaming=false", "--console-log-level=notice",
                "--summary-interval=1", "--max-tries=5", "--retry-wait=2",
                "--bt-tracker-connect-timeout=15",
                "--bt-tracker", BT_TRACKERS,
                # 端口交给 aria2 自己在 6881-6999 里找空闲的：
                # 写死一个端口会让并发任务互相抢，抢不到的那个直接报错退出
                "--listen-port=6881-6999", "--dht-listen-port=6881-6999",
                "--user-agent", UA]
        if ARIA.proxy:
            args += ["--all-proxy", ARIA.proxy]
        if ARIA.limit:
            args += ["--max-overall-download-limit", str(int(ARIA.limit) * 1024)]
        if ARIA.bt_port:
            args += ["--listen-port", str(int(ARIA.bt_port))]
        # 重连的奇数轮加协议加密：部分地区运营商/DCI 会掐 BT 明文，
        # 加密后往往就能拿到数据；下一轮再回退明文，两种都试一遍
        if int(getattr(self, "_retry_n", 0) or 0) % 2 == 1:
            args += ["--bt-force-encryption=true"]
        return args

    def _folder_size(self):
        total = 0
        try:
            for root, _, fns in os.walk(self.path):
                for fn in fns:
                    if fn.endswith((".aria2", ".torrent")):
                        continue
                    try:
                        total += os.path.getsize(os.path.join(root, fn))
                    except Exception:
                        pass
        except Exception:
            pass
        return total

    def _hint(self, errs):
        t = " ".join(errs).lower()
        if "errorcode=3" in t or "resource not found" in t:
            return "资源不存在：种子可能已失效，或暂时没有可用节点"
        if "timed out" in t or "timeout" in t:
            return "连接超时：网络不通，或需要填代理"
        if "could not resolve" in t or "name resolution" in t:
            return "域名解析失败"
        if "errorcode=13" in t:
            return ("续传记录（.aria2）丢了，而目录里已经有文件，为免误删已停下。"
                    "请到下载目录确认后再决定：留着文件就手动补回 .aria2，"
                    "或删掉这个任务重新开始。")
        if "errorcode=9" in t or "not enough" in t:
            return "磁盘空间不足"
        if "errorcode=24" in t or "forbidden" in t or "401" in t or "403" in t:
            return "源站拒绝访问（可能需要登录或代理）"
        return (errs[-1][:160] if errs else "BT 下载失败，请检查链接或网络")

    def _run(self, gen):
        import queue as _q
        try:
            folder = self.path
            os.makedirs(folder, exist_ok=True)
            exe = ARIA.exe()
            if not exe:
                self.status = "error"
                self.error = "缺少 aria2c.exe（BT 引擎组件丢失）"
                return
            # 先清掉同一任务/同一目录的残留 aria2，否则两个进程抢同一批文件，
            # 表现就是“连着一堆节点但速度一直是 0”
            kill_aria2(self.path, self.src, os.path.basename(self.path or ""))
            self._files = []
            self._multi = False
            flags = 0x08000000 if sys.platform == "win32" else 0
            proc = subprocess.Popen(
                self._args(exe), stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                creationflags=flags, universal_newlines=True,
                encoding="utf-8", errors="replace", bufsize=1)
            self._proc = proc
            lines = _q.Queue()

            def reader():
                try:
                    for ln in proc.stdout:
                        lines.put(ln)
                except Exception:
                    pass
                lines.put(None)

            threading.Thread(target=reader, daemon=True).start()
            errs = []
            last_t = time.time()
            last_sz = 0
            last_walk = 0.0
            stall_t = 0.0
            prev_dl = 0
            prev_t = time.time()
            while True:
                if self._gen != gen:
                    break
                try:
                    ln = lines.get(timeout=0.3)
                except _q.Empty:
                    ln = ""
                if ln is None:
                    break
                ln_txt = (ln or "").strip()
                if "Checksum:" in ln_txt:
                    # aria2 在核对本地已有分片：这段时间没有下载速度，
                    # 绝不能被“卡住”逻辑杀掉，否则会一遍遍重头校验
                    self._checking = True
                    stall_t = 0.0
                    self._stalled = False
                    self.speed = 0.0
                    cm = re.search(r"Checksum:#\w+ ([\d.]+)([KMGTP]?i?B)/"
                                   r"([\d.]+)([KMGTP]?i?B)", ln_txt)
                    if cm:
                        self.note = ("正在校验已有数据 %s%s / %s%s（校验完会自动开始下）"
                                     % (cm.group(1), cm.group(2),
                                        cm.group(3), cm.group(4)))
                    else:
                        self.note = "正在校验已有数据（校验完会自动开始下）"
                now = time.time()
                if now - last_t >= 1.0:
                    last_t = now
                    # 优先用 aria2 自己报的“已下载字节”算速度：比扫目录差值平滑得多，
                    # 也不会因为大盘上 108 个文件的元数据延迟而一顿一顿
                    ref = int(getattr(self, "_dl_ref", 0) or 0)
                    dt = now - prev_t
                    raw = 0.0
                    if ref > 0:
                        # aria2 自报的字节是准的：直接采用（允许变小），
                        # 否则任务重建后旧的高值会一直挂着
                        self.downloaded = ref
                        if dt > 0.2:
                            raw = max(0.0, (ref - prev_dl) / dt)
                        prev_dl, prev_t = ref, now
                    else:
                        # 兜底：3 秒才扫一次目录（频繁扫盘会让数字忽高忽低）
                        # BT 任务不用目录大小：aria2 会先把文件长度展开到全尺寸，
                        # 那样显示的“已下载”是虚高的，只有它自报的字节才准
                        if now - last_walk >= 3.0 and not isinstance(self, BtTask):
                            sz = self._folder_size()
                            last_walk = now
                            if sz > self.downloaded:
                                self.downloaded = sz
                            if last_sz and dt > 0.2:
                                raw = max(0.0, (sz - last_sz) / dt)
                            last_sz = sz
                            prev_t = now
                    self.speed = self.speed * 0.55 + raw * 0.45 if self.speed else raw
                    if raw <= 0.5 and self.speed < 0.5:
                        self.speed = 0.0
                    if getattr(self, "_checking", False):
                        stall_t = 0.0
                    elif self.speed > 0.5:
                        self._stalled = False
                        stall_t = 0.0
                    else:
                        self._stalled = True
                        if not stall_t:
                            stall_t = now
                        waited = int(now - stall_t)
                        peers = int(getattr(self, "_peers", 0) or 0)
                        seeds = int(getattr(self, "_seeds", 0) or 0)
                        if waited >= 8:
                            if peers and seeds <= 0:
                                self.note = ("已连接 %d 个节点，但做种者为 0，没人发数据"
                                             " · 已等待 %d 秒" % (peers, waited))
                            elif peers:
                                self.note = ("做种者 %d 个，但没在发数据"
                                             " · 已等待 %d 秒" % (seeds, waited))
                            else:
                                self.note = ("还没连上任何节点（tracker 无响应）"
                                             " · 已等待 %d 秒" % waited)
                        if waited >= 180:
                            tries = int(getattr(self, "_retry_n", 0) or 0)
                            if tries < 3:
                                self._retry_n = tries + 1
                                self.status = "waiting"
                                self.speed = 0.0
                                self.note = ("90 秒没有收到任何数据，正在第 %d 次重连…"
                                             % (tries + 1))
                                try:
                                    proc.kill()
                                except Exception:
                                    pass
                                return
                            self.status = "error"
                            self.speed = 0.0
                            self.error = ("长时间没有任何数据（已自动重连 3 次）。"
                                          "这个种子现在可能没有人做种，"
                                          "换一个有源的种子，或稍后点「重试」再来。")
                            try:
                                proc.kill()
                            except Exception:
                                pass
                            return
                ln = (ln or "").strip()
                if not ln:
                    continue
                m = ARIA_LINE.search(ln)
                if m:
                    gid, dn, dnu, tt, ttu, pct, cn, dl, dlu, eta = m.groups()
                    if "Checksum:" not in ln:
                        self._checking = False
                    self.gid = gid
                    t = aria_bytes(tt, ttu)
                    if t > 0:
                        self.total = t
                    try:
                        dref = aria_bytes(dn, dnu)
                        if dref > 0:
                            self._dl_ref = dref
                    except Exception:
                        pass
                    if cn:
                        try:
                            self._peers = int(cn)
                        except Exception:
                            self._peers = 0
                        sd = re.search(r"SD:(\d+)", ln)
                        try:
                            self._seeds = int(sd.group(1)) if sd else 0
                        except Exception:
                            self._seeds = 0
                        if not getattr(self, "_stalled", False):
                            self.note = ("内置 aria2 引擎 · 节点 %s · 做种者 %s"
                                         % (cn, getattr(self, "_seeds", 0)))
                    elif not getattr(self, "_stalled", False):
                        self.note = "内置 aria2 引擎 · 正在下载"
                    continue
                if ln.startswith("FILE: "):
                    p = ln[6:].strip()
                    if "(1more)" in p or re.search(r"\(\d+more\)", p):
                        self._multi = True
                        p = re.sub(r"\s*\(\d+more\)\s*$", "", p)
                    p = p.strip()
                    if p and p not in self._files:
                        self._files.append(p)
                    continue
                low = ln.lower()
                if "[error]" in low or low.startswith("exception:"):
                    errs.append(ln)
            try:
                rc = proc.wait(timeout=6)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
                rc = -1
            if self._gen != gen:
                return
            if rc != 0:
                self.status = "error"
                self.error = self._hint(errs)
                self.speed = 0
                return
            files = []
            for p in self._files:
                try:
                    if os.path.isfile(p) and os.path.getsize(p) > 0:
                        files.append(p)
                except Exception:
                    pass
            if not files:
                cand = self.path
                try:
                    if os.path.isdir(cand):
                        for root, _, fns in os.walk(cand):
                            for fn in fns:
                                fp = os.path.join(root, fn)
                                if os.path.getsize(fp) > 0:
                                    files.append(fp)
                    elif os.path.isfile(cand) and os.path.getsize(cand) > 0:
                        files.append(cand)
                except Exception:
                    pass
            if not files:
                self.status = "error"
                self.error = "下载结束但结果为空（0 字节）—— 种子可能没有可用节点"
                self.speed = 0
                return
            size = 0
            for p in files:
                try:
                    size += os.path.getsize(p)
                except Exception:
                    pass
            if len(files) > 1 or self._multi:
                folder = os.path.dirname(files[0])
                size = 0
                for root, _, fns in os.walk(folder):
                    for fn in fns:
                        if fn.endswith((".aria2", ".torrent")):
                            continue
                        try:
                            size += os.path.getsize(os.path.join(root, fn))
                        except Exception:
                            pass
                self.path = folder
            else:
                self.path = files[0]
                self.name = os.path.basename(files[0])
                self.cat = classify(self.path, self.name)
            self.downloaded = size
            if size <= 0:
                self.status = "error"
                self.error = "下载结束但结果为空（0 字节）—— 种子可能没有可用节点"
                self.speed = 0
                return
            self.total = max(self.total, size)
            self.status = "done"
            self.error = ""
            self.finished = time.time()
            self.speed = 0
            try:
                play_done_sound()
            except Exception:
                pass
        except Exception:
            self.status = "error"
            self.error = traceback.format_exc(limit=1).strip().splitlines()[-1]
            _log_exc("bttask")
        finally:
            if self.status != "done":
                self.speed = 0

    # ---- 展示 ----
    @property
    def progress(self):
        if self.total <= 0:
            return 0.0
        return min(1.0, float(self.downloaded) / float(self.total))

    @property
    def eta(self):
        if self.speed > 0 and self.total > 0:
            return max(0, (self.total - self.downloaded) / self.speed)
        return None


# ---------------- 界面 ----------------
import tkinter as tk
from tkinter import filedialog, messagebox

FONT = "Microsoft YaHei UI"


def fnt(size, bold=False):
    return (FONT, size, "bold") if bold else (FONT, size)


CHECKS = []


class UICheck(tk.Frame):
    """自绘复选框（蓝色圆角方块 + 对勾），风格对齐迅雷设置页"""

    def __init__(self, parent, text, var, cmd=None, bg=CARD, disabled=False, size=9):
        tk.Frame.__init__(self, parent, bg=bg)
        self.var = var
        self.cmd = cmd
        self.bg = bg
        self.disabled = disabled
        CHECKS.append(self)
        self.c = tk.Canvas(self, width=16, height=16, bg=bg, highlightthickness=0,
                           cursor=("arrow" if disabled else "hand2"))
        self.c.pack(side="left")
        self.l = tk.Label(self, text=text, bg=bg,
                          fg=(MUTED if disabled else CHECK_TEXT),
                          font=fnt(size), cursor=("arrow" if disabled else "hand2"))
        self.l.pack(side="left", padx=(7, 0))
        if not disabled:
            for w in (self.c, self.l):
                w.bind("<Button-1>", self.toggle)
        try:
            self.var.trace_add("write", lambda *a: self.draw())
        except Exception:
            pass
        self.draw()

    def toggle(self, e=None):
        self.var.set(not bool(self.var.get()))
        self.draw()
        if self.cmd:
            try:
                self.cmd()
            except Exception:
                _log_exc("uicheck")

    def draw(self):
        try:
            self.c.delete("all")
            on = bool(self.var.get())
            if self.disabled:
                self.c.create_rectangle(2, 2, 14, 14, fill=CARD2, outline=BORDER)
                return
            a = accent()
            if on:
                self.c.create_rectangle(1, 1, 15, 15, fill=a, outline=a)
                # 用线段画对勾，比字体符号更清晰、不会被渲染成斜杠
                self.c.create_line(4.2, 8.3, 6.8, 11.2, 11.9, 5.0, fill="#ffffff",
                                   width=1.8, capstyle="round", joinstyle="round")
            else:
                self.c.create_rectangle(1, 1, 15, 15, fill=ENTRY, outline=BORDER)
        except Exception:
            pass


def round_rect(cv, x0, y0, x1, y1, r, fill, outline=""):
    """在 Canvas 上画圆角矩形"""
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
           x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
           x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return cv.create_polygon(pts, smooth=True, splinesteps=16, fill=fill,
                             outline=(outline or fill))


class Select(tk.Frame):
    """自绘下拉选择器：圆角输入框 + 右侧箭头，点击弹出选项（配色跟随主题）"""

    def __init__(self, parent, var, values, width=150, height=32, bg=CARD,
                 on_change=None):
        tk.Frame.__init__(self, parent, bg=bg)
        self.var = var
        self.values = [v for v in values]
        self.w = width
        self.h = height
        self.on_change = on_change
        self.cv = tk.Canvas(self, width=width, height=height, bg=bg,
                            highlightthickness=0, cursor="hand2")
        self.cv.pack()
        self.cv.bind("<Button-1>", self.popup)
        try:
            self.var.trace_add("write", lambda *a: self.draw())
        except Exception:
            pass
        self.draw()

    def draw(self):
        try:
            cv = self.cv
            cv.delete("all")
            w, h = self.w, self.h
            round_rect(cv, 1, 1, w - 1, h - 1, 7, ENTRY, BORDER)
            cv.create_text(w / 2.0 - 8, h / 2.0, text=str(self.var.get()),
                           anchor="center", fill=TEXT, font=fnt(9))
            # 下拉箭头用线条画，避免字体里缺 ▾ 时显示成小圆点
            cx, cy = w - 20, h / 2.0 - 1
            cv.create_line(cx - 4, cy - 2, cx, cy + 3, cx + 4, cy - 2,
                           fill=SUB, width=1.4, capstyle="round", joinstyle="round")
        except Exception:
            pass

    def popup(self, e=None):
        try:
            m = tk.Menu(self, tearoff=0, bg=CARD, fg=TEXT, bd=0,
                        activebackground=SIDE_SEL, activeforeground=accent(),
                        font=fnt(9))
            for v in self.values:
                m.add_command(label=str(v),
                              command=lambda x=v: self.pick(x))
            m.tk_popup(self.cv.winfo_rootx(),
                       self.cv.winfo_rooty() + self.h)
        except Exception:
            _log_exc("select")

    def pick(self, v):
        try:
            self.var.set(int(v))
        except Exception:
            try:
                self.var.set(v)
            except Exception:
                pass
        self.draw()
        if self.on_change:
            try:
                self.on_change()
            except Exception:
                _log_exc("select_cb")


class Row(object):
    """下载列表中的一行"""
    def __init__(self, parent, task, app):
        self.task = task
        self.app = app
        self.f = tk.Frame(parent, bg=CARD)
        self.f.pack(fill="x")
        self.f.columnconfigure(1, weight=1)

        self.ico = tk.Canvas(self.f, width=40, height=40, bg=CARD,
                             highlightthickness=0)
        self.ico.grid(row=0, column=0, rowspan=2, padx=(16, 12), pady=(12, 4))

        head = tk.Frame(self.f, bg=CARD)
        head.grid(row=0, column=1, sticky="ew", pady=(14, 0))
        head.columnconfigure(0, weight=1)
        self.name_lbl = tk.Label(head, text=task.name, bg=CARD, fg=TEXT,
                                 font=fnt(10, True), anchor="w")
        self.name_lbl.grid(row=0, column=0, sticky="w")

        btns = tk.Frame(head, bg=CARD)
        btns.grid(row=0, column=1, sticky="e", padx=(0, 12))
        self.b_pause = self._mkbtn(btns, "暂停", self.on_pause)
        self.b_open = self._mkbtn(btns, "打开目录", self.on_open)
        self.b_del = self._mkbtn(btns, "删除", self.on_delete, color=SUB)

        self.bar = tk.Canvas(self.f, height=4, bg=CARD, highlightthickness=0)
        self.bar.grid(row=1, column=1, sticky="ew", pady=(7, 0), padx=(0, 16))
        self.bar.bind("<Configure>", lambda e: self.draw())

        self.info = tk.Label(self.f, text="", bg=CARD, fg=SUB, anchor="w",
                             font=fnt(8))
        self.info.grid(row=2, column=1, columnspan=2, sticky="w",
                       pady=(6, 12), padx=(0, 12))

        sep = tk.Frame(self.f, bg=LINE, height=1)
        sep.grid(row=3, column=0, columnspan=3, sticky="ew")

        self.refresh()

    def _mkbtn(self, parent, text, cmd, color=SUB):
        base = color
        b = tk.Label(parent, text=text, bg=CARD, fg=base, cursor="hand2",
                     font=fnt(8), padx=8, pady=2)
        b.pack(side="left", padx=(10, 0))
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.configure(fg=accent()))
        b.bind("<Leave>", lambda e: b.configure(fg=base))
        return b

    # ---- 事件 ----
    def on_pause(self):
        t = self.task
        if isinstance(t, Ed2kTask):
            if t.status == "running":
                t.pause()
                self.refresh()
                self.app.save()
                self.app.set_status("已暂停该 eD2k 任务")
            elif t.status == "paused":
                t.resume()
                self.refresh()
                self.app.save()
                self.app.set_status("已继续该 eD2k 任务")
            elif t.status == "done":
                return
            else:
                self.app.set_status("正在启动内置 eD2k 引擎（aMule）…")
                self.app.ed2k_dispatch(t)
            return
        if t.status == "running":
            t.pause()
        elif t.status == "done":
            return
        else:
            t.status = "waiting"
        self.refresh()
        self.app.save()

    def on_open(self):
        t = self.task
        fp = getattr(t, "file_path", "")
        if fp and os.path.exists(fp):
            try:
                os.startfile(fp)
                return
            except Exception:
                pass
        folder = os.path.dirname(t.path)
        try:
            os.makedirs(folder, exist_ok=True)
            os.startfile(folder)
        except Exception as e:
            messagebox.showerror("打开失败", str(e))

    def on_delete(self):
        self.app.delete_task(self.task)

    # ---- 绘制 ----
    def draw(self):
        t = self.task
        self.bar.delete("all")
        w = max(self.bar.winfo_width(), 10)
        p = t.progress
        self.bar.create_rectangle(0, 1, w, 3, fill=CARD2, width=0)
        if p > 0:
            col = GREEN if t.status == "done" else (
                RED if t.status == "error" else accent())
            self.bar.create_rectangle(0, 1, max(3, int(w * p)), 3, fill=col, width=0)
        # 左侧图标块
        self.ico.delete("all")
        ic_col = GREEN if t.status == "done" else (
            RED if t.status == "error" else accent())
        self.ico.create_rectangle(0, 0, 40, 40, fill=tint(ic_col.lower(), 0.10),
                                  width=0)
        glyph = {"done": "✔", "error": "!", "paused": "⏸"}.get(t.status, "⬇")
        if isinstance(t, Ed2kTask):
            glyph = "eD"
        elif isinstance(t, BtTask) and t.status in ("running", "waiting", "paused"):
            glyph = "磁"
        self.ico.create_text(20, 21, text=glyph, fill=ic_col,
                             font=(FONT, 11 if isinstance(t, Ed2kTask) else 13,
                                   "bold"))

    def refresh(self):
        t = self.task
        self.name_lbl.configure(text=t.name)
        if isinstance(t, Ed2kTask):
            self.b_pause.configure(text={"running": "暂停", "paused": "继续",
                                        "done": "已完成",
                                        "error": "重试"}.get(t.status, "开始下载"))
            if t.status == "error":
                info = "失败：%s" % (t.error or "内置 eD2k 引擎不可用")
            elif t.status == "done":
                info = "已完成    ·    %s    ·    内置开源引擎 aMule（GPL）" % \
                    human_size(t.total)
            elif t.status == "paused":
                info = "已暂停    ·    %s / %s    ·    %d%%    ·    内置开源引擎 aMule（GPL）" % (
                    human_size(t.downloaded), human_size(t.total),
                    int(t.progress * 100))
            elif t.status == "running":
                if t.total > 0:
                    info = "%s / %s    ·    %s/s    ·    %d%%    ·    %s    ·    内置开源引擎 aMule（GPL）" % (
                        human_size(t.downloaded), human_size(t.total),
                        human_size(t.speed), int(t.progress * 100), t.note)
                else:
                    info = "%d%%    ·    %s/s    ·    %s    ·    内置开源引擎 aMule（GPL）" % (
                        int(t.progress * 100), human_size(t.speed), t.note)
            else:
                info = "待开始    ·    %s    ·    内置开源引擎 aMule（GPL），点「开始下载」启动" % \
                    human_size(t.total)
            cat = getattr(t, "cat", "")
            if cat and t.status != "done":
                info = cat + "    ·    " + info
            self.info.configure(text=info,
                                fg=(RED if t.status == "error" else SUB))
            self.draw()
            return
        if t.status == "running":
            self.b_pause.configure(text="暂停")
            if isinstance(t, BtTask) and t.total <= 0:
                info = "正在获取种子信息、连接节点…    ·    %s    ·    %s" % (
                    human_size(t.downloaded), getattr(t, "note", ""))
            else:
                info = "%s / %s    ·    %s/s    ·    剩余 %s    ·    %s" % (
                    human_size(t.downloaded), human_size(t.total),
                    human_size(t.speed), human_time(t.eta),
                    getattr(t, "mode_label", "%d 线程" % t.conns))
        elif t.status == "waiting":
            self.b_pause.configure(text="暂停")
            info = "排队中    ·    %s / %s" % (human_size(t.downloaded), human_size(t.total))
        elif t.status == "paused":
            self.b_pause.configure(text="继续")
            info = "已暂停    ·    %s / %s    (%d%%)" % (
                human_size(t.downloaded), human_size(t.total), int(t.progress * 100))
        elif t.status == "done":
            self.b_pause.configure(text="已完成")
            info = "已完成    ·    %s    ·    %s" % (
                human_size(t.total or t.downloaded),
                time.strftime("%m-%d %H:%M", time.localtime(t.finished or t.created)))
        else:
            self.b_pause.configure(text="重试")
            info = "失败：%s" % (t.error or "未知错误")[:90]
        if t.note:
            info += "    ·    " + t.note
        cat = getattr(t, "cat", "")
        if cat:
            info = cat + "    ·    " + info
        self.info.configure(text=info,
                            fg=(RED if t.status == "error" else SUB))
        self.draw()

    def destroy(self):
        self.f.destroy()


class DoneRow(object):
    """已完成列表中的一行"""

    def __init__(self, parent, task, app):
        self.task = task
        self.f = tk.Frame(parent, bg=CARD)
        self.f.pack(fill="x")
        self.f.columnconfigure(1, weight=1)

        ico = tk.Canvas(self.f, width=40, height=40, bg=CARD, highlightthickness=0)
        ico.grid(row=0, column=0, padx=(16, 12), pady=12)
        ico.create_rectangle(0, 0, 40, 40, fill=tint(GREEN, 0.10), width=0)
        ico.create_text(20, 21, text="✔", fill=GREEN, font=(FONT, 13, "bold"))

        box = tk.Frame(self.f, bg=CARD)
        box.grid(row=0, column=1, sticky="ew", pady=10)
        tk.Label(box, text=task.name, bg=CARD, fg=TEXT, anchor="w",
                 font=fnt(10, True)).pack(anchor="w")
        sub = "%s    ·    %s" % (
            human_size(task.total or task.downloaded),
            time.strftime("%Y-%m-%d %H:%M", time.localtime(task.finished or task.created)))
        tk.Label(box, text=sub, bg=CARD, fg=SUB, anchor="w", font=fnt(8)).pack(anchor="w", pady=(3, 0))

        right = tk.Frame(self.f, bg=CARD)
        right.grid(row=0, column=2, sticky="e", padx=(0, 14))
        for text, cmd, col in (("打开文件", lambda: self._open_file(), accent()),
                               ("打开目录", lambda: self._open_dir(), SUB),
                               ("移除记录", lambda: app._remove_record(task), SUB)):
            b = tk.Label(right, text=text, bg=CARD, fg=col, cursor="hand2",
                         font=fnt(8), padx=8, pady=2)
            b.pack(side="left", padx=(10, 0))
            b.bind("<Button-1>", lambda e, c=cmd: c())

        tk.Frame(self.f, bg=LINE, height=1).grid(row=1, column=0, columnspan=3, sticky="ew")

    def _open_file(self):
        try:
            os.startfile(self.task.path)
        except Exception as e:
            messagebox.showerror("打开失败", str(e))

    def _open_dir(self):
        try:
            os.startfile(os.path.dirname(self.task.path))
        except Exception as e:
            messagebox.showerror("打开失败", str(e))


def enable_file_drop(hwnd, on_paths):
    """让窗口接受从资源管理器拖进来的文件（经典 WM_DROPFILES 方式，无第三方依赖）

    on_paths 必须是一个 list：窗口过程里只把路径塞进去，不调用任何 Tk 接口
    （在 Tcl 事件循环里重入 Tk 会让 Python 的 GIL 状态错乱，直接崩进程）。
    """
    import ctypes
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    sh = ctypes.WinDLL("shell32", use_last_error=True)
    LRES = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRES, ctypes.c_void_p, ctypes.c_uint,
                                 ctypes.c_size_t, ctypes.c_ssize_t)
    GWLP_WNDPROC = -4
    WM_DROPFILES = 0x0233
    H = ctypes.c_void_p

    if hasattr(u32, "SetWindowLongPtrW"):
        get_, set_ = u32.GetWindowLongPtrW, u32.SetWindowLongPtrW
    else:
        get_, set_ = u32.GetWindowLongW, u32.SetWindowLongW
    get_.restype = LRES
    get_.argtypes = [H, ctypes.c_int]
    set_.restype = LRES
    set_.argtypes = [H, ctypes.c_int, LRES]
    sh.DragQueryFileW.restype = ctypes.c_uint
    sh.DragQueryFileW.argtypes = [H, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
    sh.DragFinish.argtypes = [H]
    sh.DragAcceptFiles.argtypes = [H, ctypes.c_int]
    u32.CallWindowProcW.restype = LRES
    u32.CallWindowProcW.argtypes = [LRES, H, ctypes.c_uint, ctypes.c_size_t,
                                    ctypes.c_ssize_t]

    hw = H(hwnd)
    old = get_(hw, GWLP_WNDPROC)

    def _proc(h, msg, wp, lp):
        if msg == WM_DROPFILES:
            paths = []
            try:
                cnt = int(sh.DragQueryFileW(H(wp), 0xFFFFFFFF, None, 0))
                for i in range(cnt):
                    ln = int(sh.DragQueryFileW(H(wp), i, None, 0))
                    buf = ctypes.create_unicode_buffer(ln + 1)
                    sh.DragQueryFileW(H(wp), i, buf, ln + 1)
                    if buf.value:
                        paths.append(buf.value)
            except Exception:
                pass
            try:
                sh.DragFinish(H(wp))
            except Exception:
                pass
            if paths:
                try:
                    on_paths.extend(paths)
                except Exception:
                    pass
            return 0
        return u32.CallWindowProcW(LRES(old), h, msg, wp, lp)

    proc = WNDPROC(_proc)
    set_(hw, GWLP_WNDPROC, ctypes.cast(proc, ctypes.c_void_p).value)
    sh.DragAcceptFiles(hw, 1)
    return proc, old


class App(object):
    def __init__(self, root):
        self.root = root
        self.cfg = merge_cfg(load_json(CFG_PATH, {}) or {})
        CFG_CACHE.update(self.cfg)
        apply_theme(self.cfg.get("theme") or "light")
        self.cfg["accent"] = accent()
        set_proxy(self.cfg.get("proxy", ""))
        ARIA.set_proxy(self.cfg.get("proxy", ""))
        ARIA.set_limit(self.cfg.get("limit", 0))
        ARIA.bt_port = int(self.cfg.get("bt_port") or 0)
        self._acc = []
        self.limiter = TokenBucket(int(self.cfg.get("limit", 0)) * 1024)
        self.tasks = []
        self.rows = {}
        self.page = "download"
        self.tab = "downloading"
        self._last_save = 0
        self._last_clip = ""
        self._done_sig = ""
        self._build()
        self._load_tasks()
        self.apply_titlebar_theme()
        apply_frameless(self.root)
        self.root.after(120, lambda: apply_frameless(self.root))
        self.root.after(900, lambda: apply_frameless(self.root))
        self._clip_base = None
        self._inbox_last = 0
        self._closing = False
        self._ed2k_thread = None
        # 每次启动重申一次系统关联，避免注册表被迅雷/其它程序改回去后界面显示失真
        if self.cfg.get("takeover"):
            try:
                prev = self.cfg.get("takeover_prev") or {}
                ok, _msg, prev = register_magnet_handler(True, prev)
                self.cfg["takeover_prev"] = prev
                if ok:
                    self._set_cfg("takeover", True)
            except Exception:
                pass
        self._drop_hook = None
        self._drop_q = []
        self.root.after(200, self._enable_drop)
        self.root.after(800, self._drop_poll)
        self.root.after(600, self._tick)

    def apply_titlebar_theme(self):
        """标题栏/窗口边框跟随主题（失败就保持系统默认）"""
        try:
            import ctypes
            dark = 1 if THEME.get("name") == "dark" else 0
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            for attr in (20, 19):
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(ctypes.c_int(dark)), 4)
            # DWMWA_BORDER_COLOR(34)：把系统画的窗口描边改成侧栏色，避免留一条浅灰边
            try:
                hx = (SIDE or "#ffffff").lstrip("#")
                r_ = int(hx[0:2], 16); g_ = int(hx[2:4], 16); b_ = int(hx[4:6], 16)
                col = ctypes.c_int(r_ | (g_ << 8) | (b_ << 16))
                for attr in (34, 35):  # 34=BORDER_COLOR 35=CAPTION_COLOR
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(
                        hwnd, attr, ctypes.byref(col), 4)
            except Exception:
                pass
        except Exception:
            pass

    # ---------------- 布局 ----------------
    # ================= 全窗口壁纸（各区域从同一张母图裁切，拼成连续壁纸） =================
    def _wall_init(self):
        self._master_img = None
        self._master_half = None
        self._walls = []
        self._paint_job = None
        if THEME.get("name") != "pink":
            return
        try:
            art = os.path.join(BASE_DIR, "bg_list.png")
            if os.path.exists(art):
                self._master_img = tk.PhotoImage(file=art)
        except Exception:
            self._master_img = None
        try:
            art2 = os.path.join(BASE_DIR, "bg_win.png")
            if os.path.exists(art2):
                self._master_half = tk.PhotoImage(file=art2)
        except Exception:
            self._master_half = None

    def _wall_cv(self, parent, width=None, height=None, base=None):
        cv = tk.Canvas(parent, bg=(base or PAGE), highlightthickness=0, bd=0)
        if width:
            cv.configure(width=width)
        if height:
            cv.configure(height=height)
        cv._wall_base = base or PAGE
        self._walls.append(cv)
        return cv

    def _paint_walls(self):
        master = getattr(self, "_master_img", None)
        try:
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            W, H = self.root.winfo_width(), self.root.winfo_height()
        except Exception:
            return
        img = master
        half = getattr(self, "_master_half", None)
        if (half is not None and half.width() >= W and half.height() >= H
                and (master is None or half.width() <= master.width())):
            img = half
        ox = oy = 0
        if img is not None:
            iw, ih = img.width(), img.height()
            ox = int((W - iw) / 2.0)
            oy = int((H - ih) * 0.32)
            ox = min(0, max(W - iw, ox))
            oy = min(0, max(H - ih, oy))
        for cv in list(getattr(self, "_walls", [])):
            try:
                if not cv.winfo_exists():
                    continue
                w, h = cv.winfo_width(), cv.winfo_height()
                if w < 2 or h < 2:
                    continue
                if img is None or w > img.width() or h > img.height():
                    cv.delete("wall")
                    cv._wall_img = None
                    cv.configure(bg=getattr(cv, "_wall_base", PAGE))
                    continue
                px = cv.winfo_rootx() - rx
                py = cv.winfo_rooty() - ry
                sx = max(0, min(img.width() - w, px - ox))
                sy = max(0, min(img.height() - h, py - oy))
                ph = getattr(cv, "_wall_img", None)
                if ph is None or ph.width() != w or ph.height() != h:
                    ph = tk.PhotoImage(width=w, height=h)
                    cv._wall_img = ph
                    cv.delete("wall")
                    cv.create_image(0, 0, anchor="nw", image=ph, tags="wall")
                    cv.tag_lower("wall")
                ph.tk.call(ph.name, "copy", img.name, "-from", sx, sy,
                           sx + w, sy + h, "-to", 0, 0)
            except Exception:
                pass
    def _paint_later(self, _e=None):
        if getattr(self, "_paint_job", None):
            try:
                self.root.after_cancel(self._paint_job)
            except Exception:
                pass
        try:
            self._paint_job = self.root.after(40, self._paint_all)
        except Exception:
            self._paint_job = None

    def _paint_all(self):
        self._paint_job = None
        self._paint_walls()
        try:
            self._draw_hero_text()
        except Exception:
            pass

    def _draw_tagged(self, cv, tag, fn):
        try:
            cv.delete(tag)
            before = set(cv.find_all())
            fn(cv)
            for i in set(cv.find_all()) - before:
                cv.addtag_withtag(tag, i)
        except Exception:
            pass

    def _build(self):
        r = self.root
        r.title(APP_NAME)
        set_blank_window_icon(r)
        for _ms in (150, 500, 1200, 2500):
            r.after(_ms, lambda: set_blank_window_icon(r))
        r.configure(bg=PAGE)
        r.geometry("1180x760")
        r.minsize(980, 620)
        r.protocol("WM_DELETE_WINDOW", self.on_close)
        self._wall_init()

        self._build_titlebar(r)

        wrap = tk.Frame(r, bg=PAGE)
        wrap.pack(fill="both", expand=True)

        self.side_cv = self._wall_cv(wrap, width=200, base=SIDE)
        self.side_cv.pack(side="left", fill="y")
        self._build_side()

        main = tk.Frame(wrap, bg=PAGE)
        main.pack(side="left", fill="both", expand=True)

        self.top_cv = self._wall_cv(main, height=58)
        self.top_cv.pack(fill="x")
        self._build_toolbar()

        self.bar_cv = self._wall_cv(main, height=30)
        self.bar_cv.pack(side="bottom", fill="x")
        self._build_status()

        self.body = tk.Frame(main, bg=PAGE)
        self.body.pack(fill="both", expand=True)
        self.page_dl = tk.Frame(self.body, bg=PAGE)
        self.page_set = self._wall_cv(self.body)
        self._build_download(self.page_dl)
        self._build_settings(self.page_set)

        self.show_page("download")
        r.bind("<Configure>", self._paint_later)
        self.root.after(60, self._paint_all)

    # ---- 自绘顶栏 ----
    def _build_titlebar(self, r):
        cv = self._wall_cv(r, height=37)
        cv.pack(side="top", fill="x")
        self._tb = {"cv": cv, "hover": None, "press": None}
        cv.bind("<Configure>", lambda e: self._tb_draw())
        cv.bind("<Button-1>", self._tb_press)
        cv.bind("<B1-Motion>", self._tb_drag)
        cv.bind("<Motion>", self._tb_move)
        cv.bind("<Leave>", lambda e: self._tb_hover(None))
        cv.bind("<Double-Button-1>", lambda e: self._tb_click("max"))
        self._tb_draw()

    def _tb_hit(self, x):
        tb = getattr(self, "_tb", None)
        if not tb:
            return None
        w = tb["cv"].winfo_width()
        if x >= w - 46:
            return "close"
        if x >= w - 92:
            return "max"
        if x >= w - 138:
            return "min"
        return None

    def _tb_hover(self, key):
        try:
            self._tb["hover"] = key
            self._tb_draw()
        except Exception:
            pass

    def _tb_move(self, e):
        k = self._tb_hit(e.x)
        if k != self._tb.get("hover"):
            self._tb_hover(k)

    def _tb_click(self, key):
        if key == "min":
            win_minimize(self.root)
        elif key == "max":
            win_toggle_max(self.root)
            self.root.after(150, self._tb_draw)
        elif key == "close":
            self.on_close()

    def _tb_press(self, e):
        k = self._tb_hit(e.x)
        self._tb["press"] = k
        self._tb_hover(k)
        if k:
            self._tb_click(k)
        else:
            self._drag = (e.x_root, e.y_root)
            self._drag_started = False

    def _tb_draw(self):
        tb = getattr(self, "_tb", None)
        if not tb:
            return
        cv = tb["cv"]

        def draw(c):
            w = c.winfo_width()
            if w < 80:
                return
            zoom = win_is_max(self.root)
            x = w
            for key in ("close", "max", "min"):
                x0 = x - 46
                hov = (tb.get("hover") == key)
                fg = SUB
                if hov:
                    if key == "close":
                        c.create_rectangle(x0, 0, x, 36, fill="#e81123", outline="")
                        fg = "#ffffff"
                    else:
                        c.create_rectangle(x0, 0, x, 36, fill=HOVER, outline="")
                        fg = TEXT
                cx, cy = (x0 + x) / 2.0, 17
                if key == "min":
                    c.create_line(cx - 6, cy, cx + 6, cy, fill=fg, width=1)
                elif key == "max":
                    if zoom:
                        c.create_line(cx - 7, cy - 4, cx + 1, cy - 4, fill=fg, width=1)
                        c.create_line(cx + 1, cy - 4, cx + 1, cy + 1, fill=fg, width=1)
                        c.create_line(cx - 7, cy - 4, cx - 7, cy + 1, fill=fg, width=1)
                        c.create_rectangle(cx - 3, cy - 1, cx + 6, cy + 6,
                                           outline=fg, width=1)
                    else:
                        c.create_rectangle(cx - 5, cy - 5, cx + 5, cy + 5,
                                           outline=fg, width=1)
                else:
                    c.create_line(cx - 4, cy - 4, cx + 4, cy + 4, fill=fg, width=1)
                    c.create_line(cx + 4, cy - 4, cx - 4, cy + 4, fill=fg, width=1)
                x = x0
            c.create_line(0, 36, w, 36, fill=LINE, width=1)

        self._draw_tagged(cv, "tb", draw)

    def _tb_drag(self, e):
        if self._tb.get("press"):
            return
        d = getattr(self, "_drag", None)
        if not d or getattr(self, "_drag_started", False):
            return
        if abs(e.x_root - d[0]) < 4 and abs(e.y_root - d[1]) < 4:
            return
        self._drag_started = True
        if not native_drag(self.root):
            if not win_is_max(self.root):
                self.root.geometry("+%d+%d" % (e.x_root - d[0] + self.root.winfo_x(),
                                               e.y_root - d[1] + self.root.winfo_y()))
        else:
            self.root.after(120, self._after_drag)

    def _after_drag(self, n=0):
        try:
            import ctypes
            down = ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000
        except Exception:
            down = 0
        if down and n < 400:
            self.root.after(120, lambda: self._after_drag(n + 1))
            return
        self._drag_started = False
        self._drag = None
        try:
            self._tb_draw()
        except Exception:
            pass
        try:
            if not win_is_max(self.root):
                x, y = self.root.winfo_x(), self.root.winfo_y()
                w, h = self.root.winfo_width(), self.root.winfo_height()
                sw = self.root.winfo_screenwidth()
                sh = self.root.winfo_screenheight()
                nx = min(max(x, 40 - w), sw - 120)
                ny = min(max(y, 0), sh - 60)
                if (nx, ny) != (x, y):
                    self.root.geometry("+%d+%d" % (nx, ny))
        except Exception:
            pass

    # ---- 侧栏（画在壁纸上） ----
    def _build_side(self):
        self.nav = {}
        for key, label, icon in (("download", "下载", "download"),
                                 ("settings", "设置", "gear")):
            self.nav[key] = {"key": key, "label": label, "icon": icon}
        self._nav_geo = {}
        self._nav_hover_key = None
        self._logo_img = None
        try:
            logo_file = os.path.join(BASE_DIR, LOGO_NAME)
            if not os.path.exists(logo_file):
                logo_file = LOGO_PATH
            if not os.path.exists(logo_file):
                raise IOError("no logo")
            img = tk.PhotoImage(file=logo_file)
            k = max(1, int(round(img.width() / 38.0)))
            if k > 1:
                img = img.subsample(k, k)
            self._logo_img = img
        except Exception:
            self._logo_img = None
        self._char_img = None
        try:
            char_file = os.path.join(BASE_DIR, "char.png")
            if not os.path.exists(char_file):
                char_file = os.path.join(BASE_DIR, "data", "char.png")
            if os.path.exists(char_file):
                self._char_img = tk.PhotoImage(file=char_file)
        except Exception:
            self._char_img = None
        self.speed_lbl = _CvText(self.side_cv, "sidespeed", "0 B/s",
                                 redraw=self._draw_side)
        self.side_cv.bind("<Configure>", lambda e: self._draw_side())
        self.side_cv.bind("<Button-1>", self._side_click)
        self.side_cv.bind("<Motion>", self._side_move)
        self.side_cv.bind("<Leave>", lambda e: self._side_move(None))
        self._draw_side()

    def _draw_side(self):
        cv = getattr(self, "side_cv", None)
        if cv is None:
            return

        def draw(c):
            w, h = c.winfo_width(), c.winfo_height()
            if w < 80 or h < 160:
                return
            lw = 0
            if self._logo_img is not None:
                c.create_image(18, 24, anchor="nw", image=self._logo_img)
                lw = self._logo_img.width()
            else:
                c.create_text(18, 42, text="⚡", anchor="w", fill=accent(),
                              font=(FONT, 16, "bold"))
                lw = 26
            c.create_text(18 + lw + 10, 42, text=APP_NAME, anchor="w", fill=TEXT,
                          font=fnt(12, True))
            y = 92
            pink = (THEME.get("name") == "pink")
            for key in ("download", "settings"):
                item = self.nav.get(key)
                if not item:
                    continue
                x0, y0, x1, y1 = 10, y, w - 10, y + 42
                self._nav_geo[key] = (x0, y0, x1, y1)
                on = (key == self.page)
                hov = (getattr(self, "_nav_hover_key", None) == key)
                if on or hov:
                    fill = CARD if pink else (SIDE_SEL if on else HOVER)
                    round_rect(c, x0, y0, x1, y1, 9, fill)
                cy = (y0 + y1) / 2.0
                draw_icon(c, item["icon"], x0 + 18, cy, accent() if on else ICON, 16)
                c.create_text(x0 + 34, cy, text=item["label"], anchor="w",
                              fill=accent() if on else TEXT,
                              font=fnt(10, True) if on else fnt(10))
                y += 46
            by = h - 18
            c.create_text(18, by, text="当前总速度", anchor="sw", fill=MUTED, font=fnt(8))
            c.create_text(18, by - 22, text=getattr(self.speed_lbl, "_text", "0 B/s") or "0 B/s",
                          anchor="sw", fill=TEXT, font=("Consolas", 15, "bold"),
                          tags=("sidespeed",))
            if self._char_img is not None:
                c.create_image(18, by - 46, anchor="sw", image=self._char_img)

        self._draw_tagged(cv, "side", draw)

    def _nav_draw(self, item, hover=False):
        self._nav_hover_key = item["key"] if hover else None
        self._draw_side()

    def _side_click(self, e):
        for key, (x0, y0, x1, y1) in getattr(self, "_nav_geo", {}).items():
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                self.show_page(key)
                return

    def _side_move(self, e):
        k = None
        if e is not None:
            for key, (x0, y0, x1, y1) in getattr(self, "_nav_geo", {}).items():
                if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                    k = key
                    break
        if k != getattr(self, "_nav_hover_key", None):
            self._nav_hover_key = k
            self._draw_side()

    # ---- 顶部工具条（画在壁纸上） ----
    def _build_toolbar(self):
        cv = self.top_cv
        self._top_hover = None
        self._new_rect = (0, 0, 0, 0)
        self._seed_rect = (0, 0, 0, 0)
        self._paste_rect = (0, 0, 0, 0)
        self.url_var = tk.StringVar()
        self.url_ent = tk.Entry(cv, textvariable=self.url_var, bg=CARD2, fg=SUB,
                                insertbackground=TEXT, relief="flat",
                                highlightthickness=0, font=fnt(9))
        self.url_ent.insert(0, PLACEHOLDER)
        self.url_ent.bind("<FocusIn>", self._ent_in)
        self.url_ent.bind("<FocusOut>", self._ent_out)
        self.url_ent.bind("<Return>", lambda e: self.quick_add())
        self._ent_win = cv.create_window(0, 0, window=self.url_ent, anchor="nw")
        cv.bind("<Configure>", lambda e: self._draw_toolbar())
        cv.bind("<Button-1>", self._toolbar_click)
        cv.bind("<Motion>", self._toolbar_move)
        cv.bind("<Leave>", lambda e: self._toolbar_move(None))
        self._draw_toolbar()

    def _draw_toolbar(self):
        cv = getattr(self, "top_cv", None)
        if cv is None:
            return

        def draw(c):
            w = c.winfo_width()
            if w < 220:
                return
            x0, y0, nh = 22, 12, 34
            nw = 96
            hov = (self._top_hover == "new")
            round_rect(c, x0, y0, x0 + nw, y0 + nh, 8, shade() if hov else accent())
            c.create_text(x0 + nw / 2.0, y0 + nh / 2.0, text="＋  新建", fill="#ffffff",
                          font=fnt(9, True))
            self._new_rect = (x0, y0, x0 + nw, y0 + nh)
            sw = 104
            sx0 = x0 + nw + 10
            hovs = (self._top_hover == "seed")
            round_rect(c, sx0, y0, sx0 + sw, y0 + nh, 8,
                       HOVER if hovs else CARD2)
            c.create_text(sx0 + sw / 2.0, y0 + nh / 2.0, text="导入种子",
                          fill=accent() if hovs else TEXT, font=fnt(9))
            self._seed_rect = (sx0, y0, sx0 + sw, y0 + nh)
            pw = 104
            ex0 = sx0 + sw + 12
            px1 = w - 22 - pw
            if px1 - ex0 < 200:
                px1 = ex0 + 200
            round_rect(c, ex0, y0, px1, y0 + nh, 8, CARD2)
            hovp = (self._top_hover == "paste")
            round_rect(c, w - 22 - pw, y0, w - 22, y0 + nh, 8,
                       HOVER if hovp else CARD2)
            c.create_text(w - 22 - pw / 2.0, y0 + nh / 2.0, text="粘贴并下载",
                          fill=accent() if hovp else TEXT, font=fnt(9))
            self._paste_rect = (w - 22 - pw, y0, w - 22, y0 + nh)
            try:
                c.coords(self._ent_win, ex0 + 12, y0 + 8)
                c.itemconfigure(self._ent_win, width=max(120, px1 - ex0 - 24), height=18)
            except Exception:
                pass

        self._draw_tagged(cv, "top", draw)

    def _in_rect(self, e, r):
        try:
            return bool(r) and r[0] <= e.x <= r[2] and r[1] <= e.y <= r[3]
        except Exception:
            return False

    def _toolbar_click(self, e):
        if self._in_rect(e, getattr(self, "_new_rect", None)):
            self.new_task_dialog()
        elif self._in_rect(e, getattr(self, "_seed_rect", None)):
            self.import_torrent()
        elif self._in_rect(e, getattr(self, "_paste_rect", None)):
            self.paste_add()

    def _toolbar_move(self, e):
        k = None
        if e is not None:
            if self._in_rect(e, getattr(self, "_new_rect", None)):
                k = "new"
            elif self._in_rect(e, getattr(self, "_seed_rect", None)):
                k = "seed"
            elif self._in_rect(e, getattr(self, "_paste_rect", None)):
                k = "paste"
        if k != getattr(self, "_top_hover", None):
            self._top_hover = k
            self._draw_toolbar()

    # ---- 状态栏 ----
    def _build_status(self):
        cv = self.bar_cv
        self.status_lbl = _CvText(cv, "statusleft", "就绪")
        cv.bind("<Configure>", lambda e: self._draw_status())
        self._draw_status()

    def _draw_status(self):
        cv = getattr(self, "bar_cv", None)
        if cv is None:
            return

        def draw(c):
            w = c.winfo_width()
            if w < 120:
                return
            c.create_line(0, 0, w, 0, fill=LINE, width=1)
            c.create_text(22, 16, text=getattr(self.status_lbl, "_text", "就绪") or "",
                          anchor="w", fill=MUTED, font=fnt(8), tags=("statusleft",))
            c.create_text(w - 22, 16, anchor="e", fill=MUTED, font=fnt(8),
                          text="支持 HTTP / HTTPS / FTP / 磁力 / BT / eD2k · 多线程分片 · 断点续传")

        self._draw_tagged(cv, "bar", draw)

    def show_page(self, key):
        self.page = key
        self._nav_hover_key = None
        self._draw_side()
        for p in (self.page_dl, self.page_set):
            p.pack_forget()
        {"download": self.page_dl, "settings": self.page_set}[key].pack(
            fill="both", expand=True)
        self._paint_later()

    # ---- 下载页 ----
    def _build_download(self, parent):
        self.head_cv = self._wall_cv(parent, height=96)
        self.head_cv.pack(fill="x")
        self._tab_order = ("downloading", "done")
        self.tabs = {}
        for key in self._tab_order:
            self.tabs[key] = {
                "key": key,
                "text": "下载中" if key == "downloading" else "已完成",
                "lbl": _CvText(self.head_cv, "tab_" + key,
                               "下载中" if key == "downloading" else "已完成",
                               redraw=self._draw_head),
                "bbox": (0, 0, 0, 0),
            }
        self.tab_speed = _CvText(self.head_cv, "headspeed", "0 B/s",
                                 redraw=self._draw_head)
        self._head_btns = {}
        self._head_hover = None
        cv = self.head_cv
        cv.bind("<Configure>", lambda e: self._draw_head())
        cv.bind("<Button-1>", self._head_click)
        cv.bind("<Motion>", self._head_move)
        cv.bind("<Leave>", lambda e: self._head_move(None))

        self.list_holder = tk.Frame(parent, bg=PAGE)
        self.list_holder.pack(fill="both", expand=True)
        self.canvas = self._wall_cv(self.list_holder)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_list_cfg)
        self.canvas.bind("<MouseWheel>", self._on_wheel)

        self._list_off = 0
        self._hero_cap = "还没有下载任务"
        self._hero_on = False
        self.list_frame = tk.Frame(self.canvas, bg=PAGE)
        self._win = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.list_frame.bind("<Configure>", lambda e: self._sync_list())

        if self._master_img is not None:
            self.empty = _NoopPanel(lambda: self._hero_show(True),
                                    lambda: self._hero_show(False))
            self.empty_title = _CanvasCaption(self._hero_set_text)
        else:
            self.empty = tk.Frame(self.list_frame, bg=PAGE)
            tk.Label(self.empty, text="⤓", bg=PAGE, fg=EMPTY,
                     font=(FONT, 40)).pack(pady=(60, 4))
            self.empty_title = tk.Label(self.empty, text="还没有下载任务", bg=PAGE,
                                        fg=SUB, font=fnt(10))
            self.empty_title.pack()
            tk.Label(self.empty, text="点左上角「新建」，或把链接粘到输入框按回车，"
                     "也可以直接把 .torrent 拖进来",
                     bg=PAGE, fg=MUTED, font=fnt(8)).pack(pady=(6, 0))

        self.show_tab("downloading")

    def _draw_head(self):
        cv = getattr(self, "head_cv", None)
        if cv is None:
            return

        def draw(c):
            w = c.winfo_width()
            if w < 160:
                return
            x = 14
            for key in self._tab_order:
                it = self.tabs[key]
                on = (key == getattr(self, "tab", None))
                tid = c.create_text(x, 22, text=it["text"], anchor="w",
                                    fill=TEXT if on else SUB,
                                    font=fnt(11, True) if on else fnt(11),
                                    tags=("tab_" + key,))
                bb = c.bbox(tid) or (x, 0, x + 40, 0)
                tw = bb[2] - bb[0]
                it["bbox"] = (bb[0], bb[1], bb[2], bb[3])
                if on:
                    c.create_rectangle(x, 41, x + tw, 43, fill=accent(), outline="")
                x += tw + 28
            c.create_line(0, 54, w, 54, fill=LINE, width=1)
            cy = 76
            sid = c.create_text(14, cy, text=getattr(self.tab_speed, "_text", "0 B/s") or "",
                                anchor="w", fill=TEXT, font=("Consolas", 13, "bold"),
                                tags=("headspeed",))
            bb = c.bbox(sid) or (0, 0, 40, 0)
            c.create_text(bb[2] + 8, cy + 1, text="当前速度", anchor="w",
                          fill=MUTED, font=fnt(8))
            bx = w - 14
            for key, text in (("resume", "全部继续"), ("pause", "全部暂停")):
                tw = 62
                x0 = bx - tw
                hov = (self._head_hover == key)
                round_rect(c, x0, cy - 13, bx, cy + 13, 7,
                           HOVER if hov else CARD2, BORDER)
                c.create_text((x0 + bx) / 2.0, cy, text=text,
                              fill=accent() if hov else SUB, font=fnt(8))
                self._head_btns[key] = (x0, cy - 13, bx, cy + 13)
                bx = x0 - 8

        self._draw_tagged(cv, "head", draw)

    def _head_click(self, e):
        for key, r in getattr(self, "_head_btns", {}).items():
            if self._in_rect(e, r):
                (self.resume_all if key == "resume" else self.pause_all)()
                return
        for key in getattr(self, "_tab_order", ()):
            bb = self.tabs[key]["bbox"]
            if bb[0] - 10 <= e.x <= bb[2] + 10 and e.y <= 46:
                self.show_tab(key)
                return

    def _head_move(self, e):
        k = None
        if e is not None:
            for key, r in getattr(self, "_head_btns", {}).items():
                if self._in_rect(e, r):
                    k = key
                    break
        if k != getattr(self, "_head_hover", None):
            self._head_hover = k
            self._draw_head()

    def _hero_show(self, on):
        self._hero_on = bool(on)
        self._draw_hero_text()

    def _hero_set_text(self, text):
        self._hero_cap = text or "还没有下载任务"
        self._draw_hero_text()

    def _draw_hero_text(self):
        cv = getattr(self, "canvas", None)
        if cv is None or getattr(self, "_master_img", None) is None:
            return
        try:
            cv.delete("herotxt")
            if not getattr(self, "_hero_on", False):
                return
            w, h = cv.winfo_width(), cv.winfo_height()
            if w < 140 or h < 140:
                return
            x = w // 2
            cy = h - 74
            pw, ph, r_ = 330, 88, 16
            x1, y1 = x - pw // 2, cy - ph // 2
            x2, y2 = x + pw // 2, cy + ph // 2
            cv.create_polygon(
                x1 + r_, y1, x2 - r_, y1, x2, y1, x2, y1 + r_,
                x2, y2 - r_, x2, y2, x2 - r_, y2, x1 + r_, y2,
                x1, y2, x1, y2 - r_, x1, y1 + r_, x1, y1,
                smooth=1, fill=CARD, outline="", tags="herotxt")
            cv.create_text(x, cy - 11, text=getattr(self, "_hero_cap", "还没有下载任务"),
                           fill=TEXT, font=fnt(10), tags="herotxt")
            cv.create_text(x, cy + 16, text="点左上角「新建」，或把链接粘到输入框按回车，"
                           "也可以直接把 .torrent 拖进来",
                           fill=SUB, font=fnt(8), tags="herotxt")
        except Exception:
            pass

    def _on_list_cfg(self, e):
        try:
            self.canvas.itemconfigure(self._win, width=e.width)
        except Exception:
            pass
        self._sync_list()
        self._paint_later()

    def _sync_list(self):
        try:
            ch = self.list_frame.winfo_reqheight()
            vh = self.canvas.winfo_height()
            maxoff = max(0, ch - vh)
            if self._list_off > maxoff:
                self._list_off = maxoff
            self.canvas.coords(self._win, 0, -self._list_off)
            self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(), vh))
        except Exception:
            pass

    def _on_wheel(self, e):
        try:
            ch = self.list_frame.winfo_reqheight()
            vh = self.canvas.winfo_height()
            maxoff = max(0, ch - vh)
            step = -48 if e.delta > 0 else 48
            self._list_off = max(0, min(maxoff, self._list_off + step))
            self.canvas.coords(self._win, 0, -self._list_off)
        except Exception:
            pass

    def show_tab(self, key):
        self.tab = key
        self._draw_head()
        self.refresh_list()

    # ---- 设置页 ----
    def _build_settings(self, parent):
        card = tk.Frame(parent, bg=CARD, highlightthickness=1,
                        highlightbackground=LINE)
        self._set_win = parent.create_window(14, 14, window=card, anchor="nw")

        def _fit(_e=None, cv=parent):
            try:
                cv.itemconfigure(self._set_win,
                                 width=max(220, cv.winfo_width() - 28),
                                 height=max(200, cv.winfo_height() - 28))
            except Exception:
                pass

        parent.bind("<Configure>", _fit)
        self.root.after(80, _fit)

        head = tk.Frame(card, bg=CARD)
        head.pack(fill="x")
        tk.Label(head, text="设置", bg=CARD, fg=TEXT, font=fnt(11, True)).pack(
            side="left", padx=20, pady=(13, 9))
        clos = tk.Label(head, text="✕", bg=CARD, fg=SUB, font=fnt(10), cursor="hand2")
        clos.pack(side="right", padx=(0, 16))
        clos.bind("<Button-1>", lambda e: self.show_page("download"))
        clos.bind("<Enter>", lambda e: clos.configure(fg=TEXT))
        clos.bind("<Leave>", lambda e: clos.configure(fg=SUB))
        tk.Frame(card, bg=LINE, height=1).pack(fill="x")

        wrap = tk.Frame(card, bg=CARD)
        wrap.pack(fill="both", expand=True)

        nav = tk.Frame(wrap, bg=CARD, width=186)
        nav.pack(side="left", fill="y", pady=(10, 0))
        nav.pack_propagate(False)
        self.set_nav = {}
        for key, label, glyph in (("general", "通用", "general"),
                                  ("download", "下载", "download"),
                                  ("adv", "高级设置", "gear")):
            self.set_nav[key] = self._set_nav_item(nav, key, label, glyph)

        right = tk.Frame(wrap, bg=CARD)
        right.pack(side="left", fill="both", expand=True, padx=(2, 22), pady=(16, 0))
        self.set_body = right
        self.set_pages = {}
        for key in ("general", "download", "adv"):
            self.set_pages[key] = tk.Frame(right, bg=CARD)
        self._build_set_general(self.set_pages["general"])
        self._build_set_download(self.set_pages["download"])
        self._build_set_adv(self.set_pages["adv"])
        self.set_sub = "download"
        self.show_sub("download")

    def _set_nav_item(self, parent, key, label, glyph):
        """设置页左侧导航：圆角选中块 + 统一尺寸矢量图标，图标与文字严格对齐"""
        W, H = 172, 42
        cv = tk.Canvas(parent, width=W, height=H, bg=CARD, highlightthickness=0,
                       cursor="hand2")
        cv.pack(padx=(6, 0), pady=1)
        item = {"cv": cv, "key": key, "glyph": glyph, "label": label}

        def draw(on=False, hover=False):
            cv.delete("all")
            if on:
                round_rect(cv, 1, 1, W - 1, H - 1, 9, SIDE_SEL)
            elif hover:
                round_rect(cv, 1, 1, W - 1, H - 1, 9, HOVER)
            ic_col = accent() if on else ICON
            tx_col = accent() if on else TEXT
            draw_icon(cv, glyph, 25, H // 2, ic_col, 16)
            cv.create_text(46, H // 2, text=label, anchor="w", fill=tx_col,
                           font=(fnt(10, True) if on else fnt(10)))

        item["draw"] = draw
        cv.bind("<Button-1>", lambda e, k=key: self.show_sub(k))
        cv.bind("<Enter>", lambda e, i=item: i["draw"](i["key"] == self.set_sub, True))
        cv.bind("<Leave>", lambda e, i=item: i["draw"](i["key"] == self.set_sub, False))
        draw()
        return item

    def show_sub(self, key):
        self.set_sub = key
        for k, item in getattr(self, "set_nav", {}).items():
            item["draw"](k == key, False)
        for k, p in self.set_pages.items():
            p.pack_forget()
        self.set_pages[key].pack(fill="both", expand=True)

    def _set_title(self, parent, text):
        tk.Label(parent, text=text, bg=CARD, fg=TEXT, font=fnt(10, True)).pack(
            anchor="w", pady=(2, 10))

    def _set_line(self, parent, pady=(14, 12)):
        f = tk.Frame(parent, bg=CARD)
        f.pack(fill="x", pady=pady)
        tk.Frame(f, bg=LINE, height=1).pack(fill="x")

    # ---- 设置：下载 ----
    def _build_set_download(self, page):
        self._set_title(page, "接管下载")

        self.v_takeover = tk.BooleanVar(value=bool(self.cfg.get("takeover")))
        row = tk.Frame(page, bg=CARD)
        row.pack(fill="x", pady=3)
        UICheck(row, "允许千羽接管磁力 / BT 链接（magnet:、.torrent）",
                self.v_takeover, cmd=self._toggle_takeover, bg=CARD).pack(side="left")
        link = tk.Label(row, text="已接管，点击取消" if self.cfg.get("takeover")
                        else "点击写入系统关联", bg=CARD, fg=accent(), font=fnt(8),
                        cursor="hand2")
        link.pack(side="left", padx=(10, 0))
        link.bind("<Button-1>", lambda e: self._toggle_takeover(True))
        self.takeover_link = link

        self.v_clip = tk.BooleanVar(value=bool(self.cfg.get("clip")))
        UICheck(page, "自动识别剪贴板下载链接", self.v_clip,
                cmd=lambda: self._set_cfg("clip", bool(self.v_clip.get())),
                bg=CARD).pack(anchor="w", pady=(9, 0))

        tk.Label(page, text="剪贴板接管下载类型：", bg=CARD, fg=SUB,
                 font=fnt(9)).pack(anchor="w", pady=(14, 6))
        cats = tk.Frame(page, bg=CARD)
        cats.pack(fill="x")
        self.v_cats = {}
        on_cats = self.cfg.get("cats") or {}
        for c in TYPE_CATS:
            v = tk.BooleanVar(value=bool(on_cats.get(c, True)))
            self.v_cats[c] = v
            UICheck(cats, c, v, bg=CARD,
                    cmd=lambda cc=c: self._set_cfg("cats", self._cats_dict())
                    ).pack(side="left", padx=(0, 16))

        ebtn = tk.Label(page, text="编辑文件类型", bg=ENTRY, fg=TEXT, font=fnt(8),
                        padx=12, pady=5, cursor="hand2", highlightthickness=1,
                        highlightbackground=BORDER)
        ebtn.pack(anchor="w", pady=(12, 0))
        ebtn.bind("<Button-1>", lambda e: DlgTypes(self))
        ebtn.bind("<Enter>", lambda e: ebtn.configure(fg=accent(),
                                                      highlightbackground=accent()))
        ebtn.bind("<Leave>", lambda e: ebtn.configure(fg=TEXT,
                                                      highlightbackground=BORDER))

        protos = tk.Frame(page, bg=CARD)
        protos.pack(fill="x", pady=(18, 0))
        proto = self.cfg.get("proto") or {}
        self.v_proto = {}
        items = [("http", "传统下载", False), ("bt", "BT 下载", False),
                 ("emule", "eMule 下载（ed2k）", False),
                 ("magnet", "磁力链接下载", False)]
        for key, label, off in items:
            v = tk.BooleanVar(value=bool(proto.get(key, True)))
            self.v_proto[key] = v
            w = UICheck(protos, label, v, bg=CARD,
                        cmd=lambda k=key: self._set_cfg("proto", self._proto_dict()))
            w.pack(side="left", padx=(0, 18))
        if amule_available():
            up = _port_open("127.0.0.1", AMULE_EC_PORT)
            tk.Label(page, bg=CARD, fg=SUB, font=fnt(8),
                     text="eD2k 引擎：内置 %s（开源 GPL-2.0，后台无窗口）· %s" % (
                         AMULE_NAME, "运行中" if up else "未启动，加入任务时自动启动")
                     ).pack(anchor="w", pady=(6, 0))
        else:
            tk.Label(page, bg=CARD, fg=RED, font=fnt(8),
                     text="缺少内置 eD2k 引擎：请保留程序目录下的 amule 文件夹"
                     ).pack(anchor="w", pady=(6, 0))
        self.v_ed2k_auto = tk.BooleanVar(value=bool(self.cfg.get("ed2k_auto", True)))
        UICheck(page, "加入 eD2k 链接后自动开始下载（内置 aMule 引擎，不弹任何窗口）",
                self.v_ed2k_auto, bg=CARD,
                cmd=lambda: self._set_cfg("ed2k_auto", bool(self.v_ed2k_auto.get()))
                ).pack(anchor="w", pady=(4, 0))

        self._set_line(page)
        tk.Label(page, text="下载目录", bg=CARD, fg=TEXT, font=fnt(10, True)).pack(
            anchor="w", pady=(0, 8))
        drow = tk.Frame(page, bg=CARD)
        drow.pack(fill="x")
        self.v_dir = tk.StringVar(value=self.cfg.get("dir", DEFAULT_CFG["dir"]))
        de = tk.Entry(drow, textvariable=self.v_dir, bg=ENTRY, fg=TEXT,
                      relief="flat", highlightthickness=1,
                      highlightbackground=BORDER, highlightcolor=accent(),
                      insertbackground=TEXT, font=fnt(9))
        de.pack(side="left", fill="x", expand=True, ipady=7)
        de.bind("<Return>", lambda e: self._save_settings())
        de.bind("<FocusOut>", lambda e: self._save_settings())
        fb = tk.Canvas(drow, width=34, height=32, bg=ENTRY, highlightthickness=1,
                       highlightbackground=BORDER, cursor="hand2")
        fb.pack(side="left", padx=(6, 0))
        fb.create_text(17, 16, text="📁", font=(FONT, 10))
        fb.bind("<Button-1>", lambda e: self._pick_dir())

    # ---- 设置：通用 ----
    def _build_set_general(self, page):
        self._set_title(page, "通用")
        tk.Label(page, text="界面主题", bg=CARD, fg=SUB, font=fnt(9)).pack(
            anchor="w", pady=(0, 8))
        th = tk.Frame(page, bg=CARD)
        th.pack(fill="x")
        self.swatch = {}
        self._thumb_refs = {}
        cur = THEME.get("name", "light")
        for key in THEME_KEYS:
            t = THEMES[key]
            holder = tk.Frame(th, bg=CARD)
            holder.pack(side="left", padx=(0, 14))
            cv = tk.Canvas(holder, width=132, height=82, bg=CARD,
                           highlightthickness=2, cursor="hand2",
                           highlightbackground=(accent() if key == cur else BORDER))
            cv.pack()
            # 预览图：左侧栏 + 主区 + 主题色按钮（粉色主题直接用壁纸缩略图）
            thumb = None
            if key == "pink":
                try:
                    tp = os.path.join(BASE_DIR, "thumb_pink.png")
                    if os.path.exists(tp):
                        thumb = tk.PhotoImage(file=tp)
                        self._thumb_refs[key] = thumb
                except Exception:
                    thumb = None
            if thumb is not None:
                cv.create_image(2, 3, anchor="nw", image=thumb)
                cv.create_rectangle(2, 66, 42, 71, fill=t["ACCENT"], outline="")
            else:
                cv.create_rectangle(1, 1, 132, 82, fill=t["PAGE"], outline="")
                cv.create_rectangle(1, 1, 36, 82, fill=t["SIDE"], outline="")
                cv.create_rectangle(9, 12, 28, 19, fill=t["TEXT"], outline="")
                cv.create_rectangle(9, 30, 29, 37, fill=t["SIDE_SEL"], outline="")
                cv.create_rectangle(9, 44, 25, 51, fill=t["MUTED"], outline="")
                cv.create_rectangle(46, 10, 122, 30, fill=t["CARD"], outline=t["LINE"])
                cv.create_rectangle(50, 15, 74, 24, fill=t["ACCENT"], outline="")
                cv.create_rectangle(46, 38, 122, 58, fill=t["CARD"], outline=t["LINE"])
                cv.create_rectangle(50, 46, 100, 50, fill=t["LINE"], outline="")
                cv.create_rectangle(50, 48, 78, 50, fill=t["ACCENT"], outline="")
            tk.Label(holder, text=t["NAME"], bg=CARD,
                     fg=(accent() if key == cur else TEXT),
                     font=(fnt(9, True) if key == cur else fnt(9))).pack(pady=(4, 0))
            for w in (cv, holder):
                w.bind("<Button-1>", lambda e, k=key: self.set_theme(k))
            self.swatch[key] = cv
        tk.Label(page, text="切换后整个客户端的背景、侧栏、文字、按钮颜色一起变",
                 bg=CARD, fg=MUTED, font=fnt(8)).pack(anchor="w", pady=(4, 0))

        self.v_sound = tk.BooleanVar(value=bool(self.cfg.get("sound", True)))
        UICheck(page, "下载完成后提示音", self.v_sound,
                cmd=lambda: self._set_cfg("sound", bool(self.v_sound.get())),
                bg=CARD).pack(anchor="w", pady=(18, 0))

        self._set_line(page)
        tk.Label(page, text="说明", bg=CARD, fg=TEXT, font=fnt(10, True)).pack(
            anchor="w", pady=(0, 6))
        for s in ("· 每个任务按线程数切成若干分片并行下载，暂停后继续会从断点续传。",
                  "· 支持 HTTP / HTTPS / FTP 直链、磁力链接、BT 种子（.torrent）。",
                  "· eMule（ed2k）链接交给内置开源引擎 aMule 3.2.0（GPL）真正下载。",
                  "· huggingface.co 的链接若直连失败，会自动改用 hf-mirror 国内镜像。",
                  "· 设置改动即时生效并自动保存（data\\config.json）。"):
            tk.Label(page, text=s, bg=CARD, fg=SUB, justify="left",
                     font=fnt(9)).pack(anchor="w", pady=2)

    # ---- 设置：高级 ----
    def _build_set_adv(self, page):
        holder = tk.Frame(page, bg=CARD)
        holder.pack(fill="both", expand=True)
        page = holder

        def group(idx, text):
            tk.Label(page, text=text, bg=CARD, fg=TEXT, font=fnt(11, True)).grid(
                row=idx, column=0, columnspan=3, sticky="w", pady=(2, 10))

        def row(idx, label, widget, hint=""):
            tk.Label(page, text=label, bg=CARD, fg=SUB, anchor="w", width=17,
                     font=fnt(9)).grid(row=idx, column=0, sticky="w", pady=6)
            widget.grid(row=idx, column=1, sticky="w", pady=6, padx=(0, 8))

        # 提示气泡：鼠标移上去才显示说明
        def tip(widget, text):
            t = tk.Toplevel(self.root)
            t.withdraw()
            t.overrideredirect(True)
            tk.Label(t, text=text, bg=CARD2, fg=TEXT, font=fnt(8),
                     padx=8, pady=4, justify="left").pack()

            def show(e):
                t.deiconify()
                t.geometry("+%d+%d" % (widget.winfo_rootx() + 18,
                                       widget.winfo_rooty() + 22))

            def hide(e):
                t.withdraw()
            widget.bind("<Enter>", show, add="+")
            widget.bind("<Leave>", hide, add="+")
            widget.bind("<Destroy>", lambda e: t.destroy(), add="+")

        group(0, "下载任务数")

        conn_vals = [1, 2, 4, 6, 8, 12, 16, 20, 24, 32, 48, 64]
        cur_conns = int(self.cfg.get("conns", 16))
        if cur_conns not in conn_vals:
            conn_vals = sorted(conn_vals + [cur_conns])
        self.v_conns = tk.IntVar(value=cur_conns)
        s1 = Select(page, self.v_conns, conn_vals, width=150, on_change=self._save_settings)
        row(1, "原始地址线程数", s1, "1")
        tip(s1, "单个文件切成几段同时下载\n16 段已能跑满大多数线路")

        self.v_active = tk.IntVar(value=int(self.cfg.get("max_active", 3)))
        s2 = Select(page, self.v_active, [1, 2, 3, 4, 5, 6, 7, 8], width=150,
                    on_change=self._save_settings)
        row(2, "同时下载最大任务数", s2, "1")
        tip(s2, "同时跑几个任务，其余排队")

        lrow = tk.Frame(page, bg=CARD)
        lrow.grid(row=3, column=0, columnspan=2, sticky="w", pady=(12, 6), padx=(0, 8))
        lim_on = int(self.cfg.get("limit", 0)) > 0
        self.v_limit_on = tk.BooleanVar(value=lim_on)
        UICheck(lrow, "限制全局最大同时下载速度", self.v_limit_on, bg=CARD,
                cmd=self._toggle_limit).pack(side="left")
        self.v_limit = tk.IntVar(value=max(1, int(self.cfg.get("limit", 0) or 512)))
        self.limit_ent = tk.Entry(lrow, textvariable=self.v_limit, bg=ENTRY, fg=TEXT,
                                  relief="flat", width=12, justify="center",
                                  highlightthickness=1, highlightbackground=BORDER,
                                  highlightcolor=accent(), insertbackground=TEXT,
                                  font=fnt(9), disabledbackground=CARD2)
        self.limit_ent.pack(side="left", padx=(10, 0), ipady=6)
        tk.Label(lrow, text="KB/s", bg=CARD, fg=SUB, font=fnt(9)).pack(
            side="left", padx=(6, 0))
        tip(self.limit_ent, "开启后所有任务合计不超过这个速度\n0 或不勾选表示不限速")
        self.limit_ent.bind("<Return>", lambda e: self._save_settings())
        self.limit_ent.bind("<FocusOut>", lambda e: self._save_settings())
        if not lim_on:
            self.limit_ent.configure(state="disabled")

        group(4, "网络与端口")

        self.v_btport = tk.IntVar(value=int(self.cfg.get("bt_port") or 0))
        port_row = tk.Frame(page, bg=CARD)
        port_row.grid(row=5, column=1, sticky="w", pady=6)
        pe = tk.Entry(port_row, textvariable=self.v_btport, bg=ENTRY, fg=TEXT,
                      relief="flat", width=12, justify="center",
                      highlightthickness=1, highlightbackground=BORDER,
                      highlightcolor=accent(), insertbackground=TEXT, font=fnt(9))
        pe.pack(side="left", ipady=6)
        tk.Label(port_row, text="0 = 自动（被占用可改成 51413）", bg=CARD, fg=MUTED,
                 font=fnt(8)).pack(side="left", padx=(8, 0))
        tk.Label(page, text="BT 监听端口", bg=CARD, fg=SUB, anchor="w", width=17,
                 font=fnt(9)).grid(row=5, column=0, sticky="w")
        pe.bind("<Return>", lambda e: self._save_settings())
        pe.bind("<FocusOut>", lambda e: self._save_settings())

        self.v_proxy = tk.StringVar(value=self.cfg.get("proxy", ""))
        pe2 = tk.Entry(page, textvariable=self.v_proxy, bg=ENTRY, fg=TEXT, relief="flat",
                       insertbackground=TEXT, font=fnt(9), width=34, justify="center",
                       highlightthickness=1, highlightbackground=BORDER,
                       highlightcolor=accent())
        pe2.grid(row=6, column=1, sticky="w", pady=6, ipady=6)
        tk.Label(page, text="代理（可留空）", bg=CARD, fg=SUB, anchor="w", width=17,
                 font=fnt(9)).grid(row=6, column=0, sticky="w")
        pe2.bind("<Return>", lambda e: self._save_settings())
        pe2.bind("<FocusOut>", lambda e: self._save_settings())
        tk.Label(page, text="例如 http://127.0.0.1:7890；留空则用系统代理/直连",
                 bg=CARD, fg=MUTED, font=fnt(8)).grid(row=7, column=1, sticky="w",
                                                     pady=(0, 4))

        save = tk.Label(page, text="保存设置", bg=accent(), fg="#ffffff", padx=18, pady=6,
                        cursor="hand2", font=fnt(9, True))
        save.grid(row=8, column=1, sticky="w", pady=(18, 10))
        save.bind("<Button-1>", lambda e: self._save_settings())
        self._acc.append((save, "bg"))

    def _toggle_limit(self):
        on = bool(self.v_limit_on.get())
        try:
            self.limit_ent.configure(state=("normal" if on else "disabled"))
        except Exception:
            pass
        self._save_settings()

    def _cats_dict(self):
        return {c: bool(v.get()) for c, v in getattr(self, "v_cats", {}).items()}

    def _proto_dict(self):
        return {k: bool(v.get()) for k, v in getattr(self, "v_proto", {}).items()}

    def _set_cfg(self, key, val):
        self.cfg[key] = val
        CFG_CACHE.update(self.cfg)
        save_json(CFG_PATH, self.cfg)
        self.set_status("设置已保存")

    def _toggle_takeover(self, force=None):
        on = bool(self.v_takeover.get()) if force is None else not bool(
            self.cfg.get("takeover"))
        prev = self.cfg.get("takeover_prev") or {}
        ok, msg, prev = register_magnet_handler(on, prev)
        if ok:
            self.v_takeover.set(on)
            self.cfg["takeover_prev"] = prev
            self._set_cfg("takeover", on)
            self.set_status("已接管 magnet: 与 .torrent 关联" if on
                            else "已取消接管，并还原系统原有 .torrent 关联")
        else:
            self.v_takeover.set(bool(self.cfg.get("takeover")))
            self.set_status("修改系统关联失败：%s" % msg)
        try:
            self.takeover_link.configure(
                text="已接管，点击取消" if self.cfg.get("takeover") else "点击写入系统关联")
        except Exception:
            pass

    def _pick_dir(self):
        d = filedialog.askdirectory(initialdir=self.v_dir.get() or BASE_DIR)
        if d:
            self.v_dir.set(d.replace("/", "\\"))
            self._save_settings()

    def _save_settings(self):
        self.cfg["dir"] = (self.v_dir.get() or "").strip() or DEFAULT_CFG["dir"]
        try:
            self.cfg["conns"] = max(1, min(int(self.v_conns.get() or 16), 64))
            self.cfg["max_active"] = max(1, min(int(self.v_active.get() or 3), 8))
            on = bool(getattr(self, "v_limit_on", None).get()) if getattr(
                self, "v_limit_on", None) else False
            self.cfg["limit"] = max(1, int(self.v_limit.get() or 0)) if on else 0
            self.cfg["bt_port"] = max(0, min(int(self.v_btport.get() or 0), 65535))
        except Exception:
            pass
        self.cfg["proxy"] = (self.v_proxy.get() or "").strip()
        self.cfg["clip"] = bool(self.v_clip.get())
        self.cfg["sound"] = bool(self.v_sound.get())
        self.cfg["cats"] = self._cats_dict()
        self.cfg["proto"] = self._proto_dict()
        self.cfg["types"] = getattr(self, "_types_override", self.cfg.get("types") or {})
        CFG_CACHE.update(self.cfg)
        self.limiter.set_rate(self.cfg["limit"] * 1024)
        set_proxy(self.cfg["proxy"])
        ARIA.set_proxy(self.cfg["proxy"])
        ARIA.set_limit(self.cfg["limit"])
        save_json(CFG_PATH, self.cfg)
        self.set_status("设置已保存")

    # ---------------- 整体主题 ----------------
    def set_theme(self, key):
        """切换整体配色（改的是整个客户端，不只是选项本身）"""
        if key == THEME.get("name"):
            return
        apply_theme(key)
        self.cfg["theme"] = key
        self.cfg["accent"] = accent()
        CFG_CACHE.update(self.cfg)
        save_json(CFG_PATH, self.cfg)
        self._rebuild()
        self.set_status("界面主题已切换为「%s」" % THEMES[key]["NAME"])

    def _rebuild(self):
        """按当前配色重建整个界面（配色变量是模块级全局，重建后全部生效）"""
        page, tab, sub = self.page, self.tab, getattr(self, "set_sub", "download")
        for t in self.tasks:
            if t.status == "running":
                # 运行中的任务交给暂停/恢复逻辑，重建后仍会继续调度
                pass
        self._acc = []
        try:
            CHECKS.clear()
        except Exception:
            pass
        self.rows = {}
        for w in list(self.root.winfo_children()):
            try:
                w.destroy()
            except Exception:
                pass
        self._build()
        self.apply_titlebar_theme()
        apply_frameless(self.root)
        self.set_sub = sub
        self.show_sub(sub)
        self.show_page(page)
        self.show_tab(tab)
        self.refresh_list()

    def _apply_accent(self):
        a = accent()
        for w, kind in list(self._acc):
            try:
                if kind == "bg":
                    w.configure(bg=a)
                elif kind == "fg":
                    w.configure(fg=a)
            except Exception:
                pass

    # ---------------- 任务操作 ----------------
    def _enable_drop(self):
        """把窗口注册成文件拖放目标（一次就够）"""
        if getattr(self, "_drop_hook", None):
            return
        try:
            import ctypes
            if not hasattr(self, "_drop_q"):
                self._drop_q = []
            hwnd = self.root.winfo_id()
            par = ctypes.windll.user32.GetParent(hwnd)
            if par:
                hwnd = par
            self._drop_hook = enable_file_drop(hwnd, self._drop_q)
        except Exception:
            self._drop_hook = None

    def _drop_poll(self):
        """在主线程里取拖拽进来的路径（窗口过程只入队，这里才动界面）"""
        q = getattr(self, "_drop_q", None)
        try:
            if q:
                items = q[:]
                del q[:]
                if items:
                    self.drop_files(items)
        except Exception:
            pass
        try:
            self.root.after(400, self._drop_poll)
        except Exception:
            pass

    def drop_files(self, paths):
        """窗口里拖进来的文件：.torrent 直接建任务"""
        files = [p for p in (paths or []) if str(p).lower().endswith(".torrent")]
        if not files:
            self.set_status("只支持把 .torrent 种子文件拖进来")
            self.root.bell()
            return
        proto = self.cfg.get("proto") or {}
        if not proto.get("bt", True):
            if not messagebox.askyesno(
                    "BT 下载已关闭",
                    "设置 → 下载 里「BT 下载」是关闭状态。\n仍要导入并开始这些种子吗？"):
                return
        self.set_status("已接收拖入的 %d 个种子" % len(files))
        self.add_urls(files, force=True)

    def import_torrent(self):
        """手动导入本地 BT 种子（.torrent）"""
        proto = self.cfg.get("proto") or {}
        if not proto.get("bt", True):
            if not messagebox.askyesno(
                    "BT 下载已关闭",
                    "设置 → 下载 里「BT 下载」是关闭状态。\n仍要导入并开始这个种子吗？"):
                return
        try:
            init = os.path.join(os.path.expanduser("~"), "Downloads")
            if not os.path.isdir(init):
                init = BASE_DIR
        except Exception:
            init = BASE_DIR
        paths = filedialog.askopenfilenames(
            title="选择 BT 种子文件", initialdir=init,
            filetypes=[("BT 种子文件", "*.torrent"), ("所有文件", "*.*")])
        if not paths:
            return
        if isinstance(paths, str):
            paths = [paths]
        files = [p for p in paths if str(p).lower().endswith(".torrent")]
        if not files:
            messagebox.showinfo("不是种子文件", "请选择 .torrent 文件")
            return
        self.add_urls(files, force=True)

    def new_task_dialog(self):
        DlgNew(self)

    def quick_add(self):
        url = self.url_var.get().strip()
        if url == PLACEHOLDER:
            url = ""
        if not url:
            self.new_task_dialog()
            return
        self.add_urls([url])
        self.url_var.set("")
        self.url_ent.configure(fg=SUB)
        self.url_ent.insert(0, PLACEHOLDER)

    def paste_add(self):
        try:
            txt = self.root.clipboard_get()
        except Exception:
            txt = ""
        urls = [u.strip() for u in re.split(r"[\r\n\s]+", txt or "")
                if u.strip() and link_kind(u.strip()) != "bad"]
        if not urls:
            messagebox.showinfo("没有链接", "剪贴板里没有找到可下载的链接")
            return
        self.add_urls(urls)

    def add_urls(self, urls, force=False):
        folder = self.cfg.get("dir") or DEFAULT_CFG["dir"]
        proto = self.cfg.get("proto") or {}
        added, skip = 0, []
        for u in urls:
            u = (u or "").strip()
            if not u:
                continue
            k = link_kind(u)
            if k == "bad":
                skip.append("无法识别的链接")
                continue
            if k == "ed2k":
                if not force and not proto.get("emule", True):
                    skip.append("已关闭「eMule 下载（ed2k）」")
                    continue
                if not amule_available():
                    skip.append("缺少内置 eD2k 引擎（amule 目录），请保留完整程序目录")
                    continue
                t = Ed2kTask(u, folder, guess_name(u) or "eD2k 任务",
                             status="wait")
                self.tasks.append(t)
                added += 1
                if force or bool(self.cfg.get("ed2k_auto")):
                    self.ed2k_dispatch(t)
                else:
                    self.set_status("已加入 eD2k 任务（内置 aMule 引擎），点「开始下载」立即开始")
                continue
            if k == "thunder":
                skip.append("迅雷专用链接（thunder://）不支持")
                continue
            if not force:
                if k == "magnet" and not proto.get("magnet", True):
                    skip.append("已关闭「磁力链接下载」")
                    continue
                if k == "torrent" and not proto.get("bt", True):
                    skip.append("已关闭「BT 下载」")
                    continue
                if k in ("http", "ftp") and not proto.get("http", True):
                    skip.append("已关闭「传统下载」")
                    continue
            if k in ("magnet", "torrent"):
                local = (k == "torrent" and not re.match(r"(?i)^https?://", u))
                if local:
                    if not os.path.isfile(u):
                        skip.append("种子文件不存在：%s"
                                    % os.path.basename(u.replace("/", "\\")))
                        continue
                    base = torrent_name(u) or os.path.splitext(
                        os.path.basename(u.replace("/", "\\")))[0]
                elif k == "torrent":
                    base = re.sub(r"\.torrent$", "", guess_name(u), flags=re.I)
                else:
                    base = magnet_name(u)
                nm = safe_name(base or "BT任务")
                t = BtTask(u, os.path.join(folder, nm), nm,
                           conns=int(self.cfg.get("conns", 16)),
                           limiter=self.limiter, status="waiting")
                t.cat = ""
            else:
                name = guess_name(u)
                t = Task(u, os.path.join(folder, name), name,
                         conns=int(self.cfg.get("conns", 16)),
                         limiter=self.limiter, status="waiting")
                t.cat = classify(u, name)
            self.tasks.append(t)
            added += 1
        if added:
            self.show_page("download")
            self.show_tab("downloading")
            self.refresh_list()
            self.save()
            self.set_status("已添加 %d 个任务" % added)
        if skip:
            messagebox.showinfo("有链接被跳过", "\n".join(sorted(set(skip))))

    def delete_task(self, t):
        ask = messagebox.askyesnocancel(
            "删除任务", "同时删除已下载的文件吗？\n\n%s" % t.name)
        if ask is None:
            return
        if hasattr(t, "purge"):
            t.purge()
        else:
            t.pause()
        if ask:
            targets = [t.path, t.path + ".part"]
            for p in targets:
                try:
                    if os.path.isdir(p):
                        import shutil
                        shutil.rmtree(p, ignore_errors=True)
                    elif os.path.exists(p):
                        os.remove(p)
                except Exception:
                    pass
        if t in self.tasks:
            self.tasks.remove(t)
        r = self.rows.pop(id(t), None)
        if r:
            try:
                r.destroy()
            except Exception:
                pass
        self.save()
        self._done_sig = ""
        self.refresh_list()

    def pause_all(self):
        for t in self.tasks:
            if t.status == "running":
                t.pause()
        self.refresh_list()
        self.save()
        self.set_status("已全部暂停")

    def resume_all(self):
        for t in self.tasks:
            if t.status in ("paused", "error"):
                t.status = "waiting"
        self.refresh_list()
        self.save()
        self.set_status("已恢复全部任务")

    def _remove_record(self, t):
        if t in self.tasks:
            self.tasks.remove(t)
        self.save()
        self._done_sig = ""
        self.refresh_list()

    def set_status(self, msg):
        self.status_lbl.configure(text=msg)

    # ---------------- 列表渲染 ----------------
    def refresh_list(self):
        for r in self.rows.values():
            try:
                r.destroy()
            except Exception:
                pass
        self.rows = {}
        for w in self.list_frame.winfo_children():
            if w is not self.empty:
                w.destroy()
        if self.tab == "done":
            self.empty.pack_forget()
            shown = 0
            for t in self.tasks:
                if t.status == "done":
                    DoneRow(self.list_frame, t, self)
                    shown += 1
            if not shown:
                self.empty_title.configure(text="还没有已完成的任务")
                self.empty.pack(fill="both", expand=True)
            self.tabs["done"]["lbl"].configure(
                text="已完成 %d" % shown if shown else "已完成")
            return
        self.tabs["downloading"]["lbl"].configure(
            text="下载中 %d" % sum(1 for t in self.tasks if t.status != "done")
            if any(t.status != "done" for t in self.tasks) else "下载中")
        self.empty.pack_forget()
        shown = 0
        for t in self.tasks:
            if t.status == "done":
                continue
            r = Row(self.list_frame, t, self)
            self.rows[id(t)] = r
            shown += 1
        if not shown:
            self.empty_title.configure(text="还没有下载任务")
            self.empty.pack(fill="both", expand=True)

    # ---------------- 存档 ----------------
    def _load_tasks(self):
        data = load_json(TASKS_PATH, []) or []
        for d in data:
            try:
                st = d.get("status", "paused")
                if st == "running" and d.get("kind") != "ed2k":
                    st = "waiting"
                dd = dict(d, status=st)
                if d.get("kind") == "bt":
                    t = BtTask.from_dict(dd, limiter=self.limiter)
                elif d.get("kind") == "ed2k":
                    t = Ed2kTask.from_dict(dd, limiter=self.limiter)
                    if t.status == "done":
                        if not t.file_path:
                            cand = os.path.join(t.path or "", t.name)
                            if os.path.exists(cand):
                                t.file_path = cand
                        t._sync_size()
                else:
                    t = Task.from_dict(dd, limiter=self.limiter)
                    if t.status != "done" and t.total and not os.path.exists(t.path):
                        t.segs = []
                        t.downloaded = 0
                t.cat = classify(t.path or t.url, t.name)
                self.tasks.append(t)
            except Exception:
                continue
        self.refresh_list()
        self._ed2k_poll_ensure()

    def save(self):
        save_json(TASKS_PATH, [t.to_dict() for t in self.tasks])

    # ---------------- 内置 eD2k 引擎（aMule） ----------------
    def ed2k_dispatch(self, task):
        """把 eD2k 任务交给内置 aMule 引擎（后台线程，避免界面卡住）"""
        def run():
            ok = task.start()
            def done():
                try:
                    self.refresh_list()
                    self.save()
                    self.set_status(task.note if ok else
                                    ("eD2k 失败：%s" % (task.error or "未知错误")))
                    self._ed2k_poll_ensure()
                except Exception:
                    _log_exc("ed2k-done")
            try:
                self.root.after(0, done)
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

    def _ed2k_poll_ensure(self):
        th = getattr(self, "_ed2k_thread", None)
        if th is not None and th.is_alive():
            return
        self._ed2k_thread = threading.Thread(target=self._ed2k_poll_loop,
                                             daemon=True)
        self._ed2k_thread.start()

    def _ed2k_poll_loop(self):
        miss = {}
        while not getattr(self, "_closing", False):
            try:
                tasks = [t for t in list(self.tasks) if isinstance(t, Ed2kTask)]
                if not _port_open("127.0.0.1", AMULE_EC_PORT):
                    time.sleep(4)
                    continue
                items = amule_list()
                if items is not None:
                    by = dict((i.get("hash", ""), i) for i in items)
                    changed = False
                    known = set(t.hash for t in tasks)
                    fresh = [it for h, it in by.items()
                             if h and h not in known]
                    if fresh:
                        self.root.after(0, lambda f=list(fresh): self._ed2k_adopt(f))
                        changed = True
                    for t in tasks:
                        if t.status == "done":
                            continue
                        it = by.get(t.hash)
                        if it:
                            miss[t.hash] = 0
                            t.apply(it)
                            changed = True
                        else:
                            miss[t.hash] = miss.get(t.hash, 0) + 1
                            if miss[t.hash] >= 3 and t.status == "running":
                                t._finalize_file()
                                if getattr(t, "file_path", "") and \
                                        os.path.exists(t.file_path):
                                    t.status = "done"
                                    t._sync_size()
                                    t.finished = time.time()
                                    t.note = "下载完成"
                                else:
                                    t.status = "paused"
                                    t.note = "引擎里已没有该任务（可能已在引擎侧取消）"
                                changed = True
                    if changed:
                        self.root.after(0, self._ed2k_after_poll)
            except Exception:
                _log_exc("ed2k-poll")
            time.sleep(3)

    def _ed2k_adopt(self, items):
        """把引擎里已有、界面里还没有的任务接进列表（主线程执行）"""
        try:
            folder = self.cfg.get("dir") or DEFAULT_CFG["dir"]
            known = set(t.hash for t in self.tasks if isinstance(t, Ed2kTask))
            for it in items:
                h = it.get("hash") or ""
                if not h or h in known:
                    continue
                nm = it.get("name") or "eD2k 任务"
                t = Ed2kTask("ed2k://|file|%s|0|%s|/" % (nm, h), folder, nm,
                             status="running")
                t.hash = h
                t.apply(it)
                self.tasks.append(t)
            self.refresh_list()
            self.save()
        except Exception:
            _log_exc("ed2k-adopt")

    def _ed2k_after_poll(self):
        try:
            self.refresh_list()
            self.save()
        except Exception:
            _log_exc("ed2k-refresh")

    # ---------------- 主循环 ----------------
    def _tick(self):
        try:
            self._tick_once()
        except Exception:
            _log_exc("tick")
        finally:
            self.root.after(500, self._tick)

    def _tick_once(self):
        now = time.time()
        for t in self.tasks:
            dt = now - t._last_t
            if dt >= 0.4:
                # 瞬时值只用来做平均：BT 分片是成块到达的，直接显示瞬时值就会
                # 一会儿 0 B/s、一会儿满速，来回闪
                raw = max(0.0, (t.downloaded - t._last_dl) / dt) \
                    if t.status == "running" else 0.0
                t._last_dl = t.downloaded
                t._last_t = now
                hist = getattr(t, "_spd_hist", None)
                if hist is None:
                    hist = t._spd_hist = []
                hist.append(raw)
                if len(hist) > 12:
                    del hist[:-12]
                avg = sum(hist) / float(len(hist)) if hist else 0.0
                # 平均下来还有 1 KB/s 以上就不显示 0，避免闪来闪去
                t.speed = 0.0 if avg < 1024 else avg
        self._schedule()
        total = sum(t.speed for t in self.tasks)
        self.speed_lbl.configure(text="%s/s" % human_size(total))
        self.tab_speed.configure(text="%s/s" % human_size(total))
        for row in list(self.rows.values()):
            try:
                row.refresh()
            except Exception:
                _log_exc("row")
        if now - self._last_save > 6:
            self.save()
            self._last_save = now
        if self.cfg.get("clip"):
            self._check_clip()
        self._poll_inbox()

    def _poll_inbox(self):
        """第二个实例把链接写进 data\\inbox.json，这里读出来直接建任务"""
        now = time.time()
        if now - self._inbox_last < 1.0:
            return
        self._inbox_last = now
        args = _pop_inbox()
        if not args:
            return
        urls = [a for a in args if link_kind(a) != "bad"]
        if urls:
            try:
                self.root.deiconify()
                self.root.lift()
            except Exception:
                pass
            self.add_urls(urls)

    def _schedule(self):
        active = sum(1 for t in self.tasks if t.status == "running")
        limit = int(self.cfg.get("max_active", 3))
        for t in self.tasks:
            if active >= limit:
                break
            if t.status == "waiting":
                t.start()
                active += 1
        if any(t.status == "done" for t in self.tasks):
            sig = "|".join("%s:%d" % (id(t), int(t.finished or 0))
                           for t in self.tasks if t.status == "done")
            if sig != self._done_sig:
                self._done_sig = sig
                if self.tab == "downloading":
                    self.refresh_list()

    def _check_clip(self):
        try:
            txt = self.root.clipboard_get()
        except Exception:
            return
        # 启动后第一次取到的内容当基线，不当作"新复制的链接"
        if self._clip_base is None:
            self._clip_base = txt or ""
            self._last_clip = txt or ""
            return
        if not txt or txt == self._last_clip:
            return
        self._last_clip = txt
        s = txt.strip()
        if len(s) > 2000:
            return
        k = link_kind(s)
        if k in ("bad", "thunder"):
            return
        proto = self.cfg.get("proto") or {}
        if k == "magnet" and not proto.get("magnet", True):
            return
        if k == "torrent" and not proto.get("bt", True):
            return
        if k == "ed2k" and not proto.get("emule", True):
            return
        if k in ("http", "ftp") and not proto.get("http", True):
            return
        cat = classify(s, magnet_name(s) if k == "magnet" else guess_name(s))
        cats = self.cfg.get("cats") or {}
        if not cats.get(cat, True):
            return
        label = {"magnet": "磁力链接", "torrent": "BT 种子",
                 "ed2k": "eD2k 链接"}.get(k, cat + " 链接")
        # 不弹窗：直接填进地址栏，回车即下载（状态栏给出提示）
        try:
            if self.url_ent.get() == PLACEHOLDER:
                self.url_ent.delete(0, "end")
            self.url_var.set(s)
            self.url_ent.configure(fg=TEXT)
            self.set_status("剪贴板发现%s，已填入地址栏，回车即开始下载" % label)
        except Exception:
            pass
        try:
            self.root.focus_force()
        except Exception:
            pass

    def _ent_in(self, e):
        if self.url_ent.get() == PLACEHOLDER:
            self.url_ent.delete(0, "end")
            self.url_ent.configure(fg=TEXT)

    def _ent_out(self, e):
        if not self.url_ent.get().strip():
            self.url_ent.insert(0, PLACEHOLDER)
            self.url_ent.configure(fg=SUB)

    def on_close(self):
        self._closing = True
        for t in self.tasks:
            # eD2k 任务交给内置引擎继续跑，不在这里暂停
            if t.status == "running" and not isinstance(t, Ed2kTask):
                t.pause()
                t.status = "waiting"
        self.save()
        try:
            ARIA.stop()
        except Exception:
            pass
        kill_aria2()      # 关窗时把 aria2 收干净，避免下次启动互相抢文件
        try:
            self.root.destroy()
        except Exception:
            pass


# ---------------- 新建任务对话框 ----------------
class DlgNew(tk.Toplevel):
    def __init__(self, app):
        tk.Toplevel.__init__(self, app.root)
        self.app = app
        self.title("新建下载")
        self.configure(bg=PAGE)
        self.geometry("720x430")
        self.transient(app.root)
        self.grab_set()

        tk.Label(self, text="下载链接（每行一个，支持批量）", bg=PAGE, fg=SUB,
                 font=fnt(9)).place(x=24, y=16)

        self.txt = tk.Text(self, bg=CARD2, fg=TEXT, insertbackground=TEXT,
                           relief="flat", font=("Consolas", 9), wrap="none", height=8)
        self.txt.place(x=24, y=42, width=672, height=150)
        try:
            clip = self.clipboard_get()
            if clip and clip.strip().startswith("http"):
                self.txt.insert("1.0", clip.strip())
        except Exception:
            pass

        tk.Label(self, text="保存到", bg=PAGE, fg=SUB, font=fnt(9)).place(x=24, y=208)
        self.v_dir = tk.StringVar(value=app.cfg.get("dir", DEFAULT_CFG["dir"]))
        e = tk.Entry(self, textvariable=self.v_dir, bg=CARD2, fg=TEXT, relief="flat",
                     insertbackground=TEXT, font=fnt(9))
        e.place(x=88, y=205, width=520, height=28)
        b = tk.Label(self, text="浏览", bg=CARD2, fg=TEXT, padx=12, pady=4, cursor="hand2",
                     font=fnt(9))
        b.place(x=618, y=204)
        b.bind("<Button-1>", lambda ev: self._browse())

        tk.Label(self, text="线程数", bg=PAGE, fg=SUB, font=fnt(9)).place(x=24, y=252)
        self.v_conns = tk.IntVar(value=int(app.cfg.get("conns", 16)))
        tk.Spinbox(self, from_=1, to=64, textvariable=self.v_conns, bg=CARD2, fg=TEXT,
                   relief="flat", width=6, buttonbackground=CARD2,
                   font=fnt(9)).place(x=88, y=250, height=28)
        tk.Label(self, text="（源站支持 Range 时才有加速效果）", bg=PAGE, fg=MUTED,
                 font=fnt(8)).place(x=185, y=256)

        ok = tk.Label(self, text="开始下载", bg=accent(), fg="#fff", padx=22, pady=7,
                      cursor="hand2", font=fnt(9, True))
        ok.place(x=530, y=352)
        ok.bind("<Button-1>", lambda ev: self._ok())
        cancel = tk.Label(self, text="取消", bg=CARD2, fg=TEXT, padx=18, pady=7,
                          cursor="hand2", font=fnt(9))
        cancel.place(x=632, y=352)
        cancel.bind("<Button-1>", lambda ev: self.destroy())

        self.bind("<Return>", lambda ev: self._ok())
        self.bind("<Escape>", lambda ev: self.destroy())

    def _browse(self):
        d = filedialog.askdirectory(initialdir=self.v_dir.get() or BASE_DIR)
        if d:
            self.v_dir.set(d.replace("/", "\\"))

    def _ok(self):
        try:
            self._start()
        except Exception as e:
            messagebox.showerror("出错了", "%s" % e)

    def _start(self):
        raw = self.txt.get("1.0", "end")
        urls = [u.strip() for u in re.split(r"[\r\n\s]+", raw)
                if u.strip() and link_kind(u.strip()) != "bad"]
        if not urls:
            messagebox.showwarning("没有链接",
                                   "请至少填写一个 http/https/ftp/磁力 链接")
            return
        folder = self.v_dir.get().strip() or DEFAULT_CFG["dir"]
        self.app.cfg["dir"] = folder
        self.app.cfg["conns"] = max(1, min(int(self.v_conns.get() or 16), 64))
        save_json(CFG_PATH, self.app.cfg)
        self.app.add_urls(urls)
        self.destroy()


# ---------------- 编辑文件类型 ----------------
class DlgTypes(tk.Toplevel):
    def __init__(self, app):
        tk.Toplevel.__init__(self, app.root)
        self.app = app
        self.title("编辑文件类型")
        self.configure(bg=PAGE)
        self.geometry("660x540")
        self.transient(app.root)
        self.grab_set()
        self.resizable(False, False)

        tk.Label(self, text="每类扩展名用空格分隔，改完点保存", bg=PAGE, fg=SUB,
                 font=fnt(9)).pack(anchor="w", padx=22, pady=(16, 8))

        body = tk.Frame(self, bg=PAGE)
        body.pack(fill="both", expand=True, padx=22)
        types = dict(default_types())
        types.update({k: v for k, v in (app.cfg.get("types") or {}).items()
                      if isinstance(v, list)})
        self.vars = {}
        for cat in TYPE_CATS:
            row = tk.Frame(body, bg=PAGE)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=cat, bg=PAGE, fg=TEXT, width=6, anchor="w",
                     font=fnt(9, True)).pack(side="left")
            v = tk.StringVar(value=" ".join(types.get(cat) or []))
            self.vars[cat] = v
            e = tk.Entry(row, textvariable=v, bg=ENTRY, fg=TEXT, relief="flat",
                         highlightthickness=1, highlightbackground=BORDER,
                         insertbackground=TEXT, font=("Consolas", 9))
            e.pack(side="left", fill="x", expand=True, ipady=5)

        btns = tk.Frame(self, bg=PAGE)
        btns.pack(fill="x", padx=22, pady=16)
        ok = tk.Label(btns, text="保存", bg=accent(), fg="#fff", padx=20, pady=6,
                      cursor="hand2", font=fnt(9, True))
        ok.pack(side="right")
        ok.bind("<Button-1>", lambda e: self._save())
        cancel = tk.Label(btns, text="取消", bg=CARD2, fg=TEXT, padx=18, pady=6,
                          cursor="hand2", font=fnt(9))
        cancel.pack(side="right", padx=(0, 10))
        cancel.bind("<Button-1>", lambda e: self.destroy())
        self.bind("<Escape>", lambda e: self.destroy())

    def _save(self):
        d = {}
        for cat, v in self.vars.items():
            exts = [x.lower().lstrip(".") for x in re.split(r"[\s,;]+", v.get()) if x.strip()]
            d[cat] = exts
        self.app.cfg["types"] = d
        CFG_CACHE["types"] = d
        save_json(CFG_PATH, self.app.cfg)
        self.app.set_status("文件类型已保存")
        self.destroy()


# ---------------- 命令行自测 ----------------
def cli(url, outdir, secs=900):
    os.makedirs(outdir, exist_ok=True)
    k = link_kind(url)
    lim = TokenBucket(0)
    if k in ("magnet", "torrent"):
        if k == "magnet":
            nm = magnet_name(url)
        else:
            nm = torrent_name(url) or os.path.splitext(
                os.path.basename(url.replace("/", "\\")))[0]
        nm = safe_name(nm or "BT任务")
        path = os.path.join(outdir, nm)
        t = BtTask(url, path, nm, conns=16, limiter=lim, status="waiting")
    else:
        path = os.path.join(outdir, guess_name(url))
        t = Task(url, path, guess_name(url), conns=16, limiter=lim,
                 status="waiting")
    print("URL :", url)
    print("类型:", k, "->", path)
    t0 = time.time()
    t.start()
    last = 0
    while t.status == "running":
        time.sleep(1)
        if time.time() - t0 > secs:
            t.pause()
            print("超时退出")
            break
        d = t.downloaded
        print("  %s / %s  %.1f MB/s  %s" % (
            human_size(d), human_size(t.total), (d - last) / 1048576.0, t.note))
        last = d
    print("状态:", t.status, "错误:", t.error, "备注:", t.note)
    if k in ("magnet", "torrent"):
        size = t._folder_size()
    else:
        size = os.path.getsize(t.path) if os.path.exists(t.path) else 0
    print("耗时: %.1fs  文件大小: %s" % (time.time() - t0, human_size(size)))
    return 0 if t.status == "done" else 1


def _log_path(name):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
    except Exception:
        pass
    return os.path.join(DATA_DIR, name)


def install_crash_logging():
    """把未捕获异常、线程异常、原生崩溃都写进 data 目录，方便排查"""
    try:
        import faulthandler
        f = open(_log_path("crash.log"), "ab", buffering=0)
        faulthandler.enable(f)
    except Exception:
        pass

    def _hook(t, v, tb):
        try:
            with io.open(_log_path("error.log"), "a", encoding="utf-8") as f:
                f.write("\n[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"),
                                          "".join(traceback.format_exception(t, v, tb))))
        except Exception:
            pass

    sys.excepthook = _hook
    try:
        def _thook(args):
            _hook(args.exc_type, args.exc_value, args.exc_traceback)
        threading.excepthook = _thook
    except Exception:
        pass


def main():
    install_crash_logging()
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    if "--cli" in sys.argv:
        i = sys.argv.index("--cli")
        url = sys.argv[i + 1]
        outdir = sys.argv[i + 2] if len(sys.argv) > i + 2 else os.path.join(BASE_DIR, "test_out")
        try:
            secs = int(sys.argv[i + 3])
        except Exception:
            secs = 900
        sys.exit(cli(url, outdir, secs))
    pending = [a for a in sys.argv[1:]
               if not a.startswith("--") and link_kind(a) != "bad"]
    # 已经有千羽在跑：把这次带来的链接塞进收件箱后退出，避免两个实例抢同一份任务表
    if not take_single_instance():
        return
    kill_aria2()          # 清上次异常退出留下的 aria2 孤儿
    root = tk.Tk()
    app = App(root)
    if pending:
        root.after(500, lambda: app.add_urls(pending))
    try:
        root.mainloop()
    except Exception:
        try:
            with io.open(_log_path("error.log"), "a", encoding="utf-8") as f:
                f.write("\n[%s] mainloop 异常\n%s" % (
                    time.strftime("%Y-%m-%d %H:%M:%S"), traceback.format_exc()))
        except Exception:
            pass


if __name__ == "__main__":
    main()
