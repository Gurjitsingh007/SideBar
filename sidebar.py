#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SideBar - a hover side panel for Windows 10/11 (PyQt6, single file)

  * Frameless, always-on-top panel docked to the LEFT edge of the primary screen
  * Slides open on hover / left-edge push / global hotkey, slides away when you leave
  * Goals, Checklist and Notes (Notion-style editor with "/" menu and Markdown shortcuts)
  * Emoji icons, per-item colours, drag-to-reorder, in-place editing
  * Autosaves to %APPDATA%\\SideBar\\data.json (atomic write), tray icon, autostart

Run:  pythonw sidebar.py      (or  python sidebar.py  to see errors in a console)
Requires:  pip install PyQt6
"""
import sys
import os
import re
import json
import time
import uuid
import shutil
import tempfile
import ctypes
from contextlib import contextmanager

from PyQt6.QtCore import (
    Qt, QTimer, QPoint, QPointF, QPropertyAnimation, QEasingCurve, QAbstractAnimation,
    QEvent, QDate, QSize, QLockFile, QObject, QAbstractNativeEventFilter, pyqtSignal)
from PyQt6.QtGui import (
    QAction, QColor, QCursor, QFont, QGuiApplication, QIcon, QKeySequence, QPainter,
    QPalette, QPen, QPixmap, QSyntaxHighlighter, QTextCharFormat, QTextCursor)
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCalendarWidget, QCheckBox, QFileDialog,
    QFrame, QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit, QListView, QListWidget,
    QListWidgetItem, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSpinBox,
    QStackedLayout, QStackedWidget, QSystemTrayIcon, QTextEdit, QToolButton, QVBoxLayout,
    QWidget)

# =============================================================================
# Constants, defaults, themes
# =============================================================================
APP = "SideBar"
HANDLE_W = 10                                   # width of the always-visible strip
IS_WIN = sys.platform == "win32"
DATA_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP)
DATA_FILE = os.path.join(DATA_DIR, "data.json")
LOG_FILE = os.path.join(DATA_DIR, "error.log")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
HOTKEY_ID = 0x5342
WM_HOTKEY = 0x0312

DEFAULT_SETTINGS = dict(show_delay=120, hide_delay=450, anim_ms=200, panel_width=380,
                        hotkey="Ctrl+Alt+S", edge_trigger=True, theme="dark", pinned=False)

COLORS = [("Red", "#e5534b"), ("Orange", "#e0883a"), ("Yellow", "#d9b43a"), ("Green", "#4dab9a"),
          ("Blue", "#529cca"), ("Purple", "#9a6dd7"), ("Pink", "#d9669f"), ("Gray", "#8a8a8a")]

THEMES = {
    "dark": dict(bg="#191919", surface="#252525", hover="#2d2d2d", border="#303030",
                 text="#e8e8e6", dim="#8c8c8a", accent="#529cca", track="#363636",
                 green="#4dab9a", red="#e5645b", warn="#d9a441", input="#202020", scroll="#454545"),
    "light": dict(bg="#ffffff", surface="#f7f6f3", hover="#efeeea", border="#e3e2de",
                  text="#37352f", dim="#9b9a97", accent="#2383e2", track="#e6e5e1",
                  green="#2f9e7a", red="#d44c47", warn="#c08a1e", input="#ffffff", scroll="#d3d2ce"),
}
THEME = dict(THEMES["dark"])                    # the live palette used by custom painting

QSS = """
* { font-family: "Segoe UI Variable Text","Segoe UI",sans-serif; font-size: 13px; color: @text@; }
QToolTip { background: @surface@; color: @text@; border: 1px solid @border@; padding: 4px 6px; }
#root { background: @bg@; border: 1px solid @border@; border-left: none;
        border-top-right-radius: 14px; border-bottom-right-radius: 14px; }
QLabel { background: transparent; }
QLabel#title { font-size: 15px; font-weight: 600; }
QLabel#dim, QLabel#empty, QLabel#grip { color: @dim@; }
QLabel#empty { padding: 28px 10px; }
QLabel#notetitle { font-weight: 600; }
QLabel#h { color: @dim@; font-size: 11px; font-weight: 600; }
QLineEdit { background: @input@; border: 1px solid @border@; border-radius: 7px; padding: 5px 8px;
            selection-background-color: @accent@; selection-color: #ffffff; }
QLineEdit:focus { border: 1px solid @accent@; }
QLineEdit#rowedit { padding: 2px 6px; border: 1px solid @accent@; }
QSpinBox, QKeySequenceEdit { background: @input@; border: 1px solid @border@; border-radius: 7px; padding: 3px 6px; }
QSpinBox QLineEdit, QKeySequenceEdit QLineEdit { border: none; padding: 0; background: transparent; }
QSpinBox::up-button, QSpinBox::down-button { width: 0; border: none; }
QPushButton { background: @surface@; border: 1px solid @border@; border-radius: 7px; padding: 5px 12px; }
QPushButton:hover { background: @hover@; }
QPushButton:disabled { color: @dim@; }
QPushButton#tab { background: transparent; border: none; color: @dim@; font-weight: 600; padding: 6px 4px; }
QPushButton#tab:hover { background: @hover@; }
QPushButton#tab:checked { background: @surface@; color: @text@; }
QToolButton { background: transparent; border: none; border-radius: 6px; padding: 2px; }
QToolButton:hover { background: @hover@; }
QToolButton:checked { background: @hover@; color: @accent@; }
QToolButton#xbtn { color: @dim@; font-size: 11px; }
QToolButton#xbtn:hover { color: @red@; }
QToolButton#iconbtn { font-size: 16px; }
QToolButton#iconbtn[empty="true"] { color: @dim@; }
QToolButton#pill { color: @dim@; font-size: 11px; padding: 2px 7px; border: 1px solid @border@; border-radius: 10px; }
QToolButton#pill[state="overdue"] { color: @red@; border-color: @red@; }
QToolButton#pill[state="soon"] { color: @warn@; border-color: @warn@; }
QFrame#row { background: transparent; border-radius: 8px; }
QFrame#row:hover { background: @hover@; }
QFrame#dropline { background: @accent@; border-radius: 1px; }
QFrame#popup { background: @surface@; border: 1px solid @border@; border-radius: 10px; }
QListWidget { background: transparent; border: none; outline: none; }
QListWidget::item { border-radius: 6px; }
QListWidget::item:hover { background: @hover@; }
QListWidget::item:selected { background: @hover@; color: @text@; }
QListWidget#slash { background: @surface@; border: 1px solid @border@; border-radius: 8px; padding: 4px; }
QListWidget#slash::item { padding: 5px 8px; border-radius: 5px; }
QMenu { background: @surface@; border: 1px solid @border@; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 6px 20px 6px 10px; border-radius: 5px; }
QMenu::item:selected { background: @hover@; }
QMenu::separator { height: 1px; background: @border@; margin: 4px 6px; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 6px; margin: 0; }
QScrollBar::handle:vertical { background: @scroll@; border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: @dim@; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { height: 0; }
QTextEdit#editor { background: transparent; border: none; font-size: 14px;
                   selection-background-color: @accent@; selection-color: #ffffff; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid @dim@; border-radius: 4px; background: @input@; }
QCheckBox::indicator:checked { background: @accent@; border-color: @accent@; }
QCalendarWidget QWidget { background: @surface@; }
QCalendarWidget QToolButton { color: @text@; background: transparent; padding: 4px 8px; }
QCalendarWidget QAbstractItemView:enabled { color: @text@; background: @surface@; outline: none;
        selection-background-color: @accent@; selection-color: #ffffff; }
QCalendarWidget QAbstractItemView:disabled { color: @dim@; }
QMessageBox, QDialog { background: @bg@; }
"""


def build_qss():
    s = QSS
    for k, v in THEME.items():
        s = s.replace("@" + k + "@", v)
    return s


def make_palette():
    p = QPalette()
    pairs = ((QPalette.ColorRole.Window, "bg"), (QPalette.ColorRole.WindowText, "text"),
             (QPalette.ColorRole.Base, "input"), (QPalette.ColorRole.AlternateBase, "surface"),
             (QPalette.ColorRole.Text, "text"), (QPalette.ColorRole.Button, "surface"),
             (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.Highlight, "accent"),
             (QPalette.ColorRole.ToolTipBase, "surface"), (QPalette.ColorRole.ToolTipText, "text"),
             (QPalette.ColorRole.PlaceholderText, "dim"))
    for role, key in pairs:
        p.setColor(role, QColor(THEME[key]))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    return p


# Emoji for the picker: "emoji keywords..." (searchable)
EMOJI_DATA = """😀 smile happy grin face
😂 laugh joy tears lol
🙂 slight smile
😉 wink
😍 love heart eyes
😎 cool sunglasses
🤔 think hmm
😴 sleep tired zzz
😭 cry sad
😡 angry mad
🥳 party celebrate
🤯 mind blown
👍 thumbs up yes good
👎 thumbs down no bad
👏 clap applause
🙏 pray thanks please
💪 strong muscle workout gym
👀 eyes look
🧠 brain mind think
❤️ heart love red
🧡 orange heart
💛 yellow heart
💚 green heart
💙 blue heart
💜 purple heart
🖤 black heart
🔥 fire hot
⭐ star favorite
🌟 glowing star
✨ sparkles magic
⚡ lightning energy fast
💡 idea bulb light
🎯 target goal aim
🏆 trophy win award
🥇 gold medal first
🚀 rocket launch startup
✅ check done complete
☑️ checkbox tick
❌ cross no wrong
⚠️ warning caution
❗ important exclamation
❓ question
📌 pin
📍 location pin place
📎 paperclip attach
🔗 link
🔒 lock secure
🔑 key
🔔 bell notify reminder
⏰ alarm clock time
⏳ hourglass wait
📅 calendar date schedule
🗓️ calendar planner
🕒 clock time
📝 note memo write
📓 notebook
📚 books study read
📖 book open read
✏️ pencil write
🖊️ pen
📄 document page file
📁 folder
🗂️ folders organize
📊 chart bar stats
📈 chart up growth profit trading
📉 chart down loss trading
💹 chart market stock
💰 money bag cash
💵 dollar cash money
💳 credit card payment
🪙 coin crypto
🏦 bank
🧾 receipt bill
🛒 cart shopping groceries
🎁 gift present
🎂 cake birthday
🎉 party popper celebrate
🎈 balloon
🎵 music note song
🎧 headphones listen
🎮 game controller gaming
🎬 movie film clapper
📷 camera photo
🎨 art palette paint design
🎭 theater drama
🏠 home house
🏢 office building work
🏫 school college
🎓 graduation study degree
💼 briefcase work job
💻 laptop computer code
🖥️ desktop computer
⌨️ keyboard typing
🖱️ mouse
📱 phone mobile
🔋 battery
🔌 plug power
🛠️ tools build fix
⚙️ gear settings
🔧 wrench
🔬 microscope science research
🧪 test tube chemistry lab
🧬 dna biology
🤖 robot ai bot
👾 alien game
🐍 snake python code
☕ coffee tea drink
🍵 tea green
🍕 pizza food
🍔 burger food
🍎 apple fruit health
🥗 salad healthy diet
🍳 egg cooking breakfast
🍜 noodles ramen food
🍰 dessert cake sweet
💧 water drop hydrate
🏃 run running exercise
🚴 bike cycling
🏋️ weights lift gym
🧘 yoga meditate calm
⚽ football soccer sport
🏏 cricket sport
🏸 badminton
🏀 basketball
🎾 tennis
♟️ chess strategy
🧩 puzzle
🎲 dice game
🌍 earth world globe
🌙 moon night
☀️ sun day
⛅ cloud sun weather
🌧️ rain weather
❄️ snow cold winter
🌈 rainbow
🌱 seedling plant grow
🌳 tree nature
🌸 blossom flower
🍀 clover luck
🐶 dog pet
🐱 cat pet
🦄 unicorn
🐝 bee busy
🦋 butterfly
🚗 car drive
✈️ airplane travel flight
🚆 train travel
🚲 bicycle
🧳 luggage travel trip
🗺️ map travel
🏖️ beach holiday vacation
⛰️ mountain hike
🛏️ bed sleep
🧹 broom clean chores
🧺 laundry basket
🛍️ shopping bags
👕 shirt clothes
💊 pill medicine health
🩺 stethoscope doctor health
🦷 tooth dentist
💬 chat speech message
📧 email mail
📞 phone call
📢 megaphone announce
🔍 search magnify find
🔖 bookmark
🏷️ tag label
♻️ recycle
🔄 repeat refresh sync habit
➕ plus add
➖ minus
✔️ tick
🔴 red circle
🟠 orange circle
🟡 yellow circle
🟢 green circle
🔵 blue circle
🟣 purple circle
⚫ black circle
⚪ white circle
🟥 red square
🟩 green square
🟦 blue square
🚩 flag red
🏁 finish flag race
💎 gem diamond
👑 crown king
🕊️ dove peace
🙌 raised hands praise
🤝 handshake deal
🧭 compass direction
🪴 potted plant
📦 package box
🗑️ trash delete bin"""
EMOJI = [(ln.split(" ", 1)[0], ln.split(" ", 1)[1] if " " in ln else "")
         for ln in EMOJI_DATA.splitlines() if ln.strip()]


# =============================================================================
# Data layer: sanitising, atomic writes, store with debounced autosave
# =============================================================================
def new_id():
    return uuid.uuid4().hex[:12]


def now_str():
    return time.strftime("%Y-%m-%d %H:%M")


def _s(v, d="", n=500):
    return v[:n] if isinstance(v, str) else d


def _n(v, d, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return d
    return int(max(lo, min(hi, v)))


def _col(v):
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else ""


def _date(v):
    return v if isinstance(v, str) and QDate.fromString(v, "yyyy-MM-dd").isValid() else ""


def _id(v):
    return v if isinstance(v, str) and v else new_id()


def sanitize(raw):
    """Turn arbitrary parsed JSON into a valid data dict (raises if it is not an object)."""
    if not isinstance(raw, dict):
        raise ValueError("The file does not contain a SideBar data object.")
    rs = raw.get("settings") if isinstance(raw.get("settings"), dict) else {}
    d = DEFAULT_SETTINGS
    s = dict(
        show_delay=_n(rs.get("show_delay"), d["show_delay"], 0, 3000),
        hide_delay=_n(rs.get("hide_delay"), d["hide_delay"], 0, 5000),
        anim_ms=_n(rs.get("anim_ms"), d["anim_ms"], 60, 800),
        panel_width=_n(rs.get("panel_width"), d["panel_width"], 260, 700),
        hotkey=_s(rs.get("hotkey"), d["hotkey"], 40) or d["hotkey"],
        edge_trigger=rs["edge_trigger"] if isinstance(rs.get("edge_trigger"), bool) else True,
        theme="light" if rs.get("theme") == "light" else "dark",
        pinned=rs["pinned"] if isinstance(rs.get("pinned"), bool) else False)

    def items(key):
        v = raw.get(key)
        return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []

    goals = [dict(id=_id(g.get("id")), title=_s(g.get("title"), "Untitled") or "Untitled",
                  icon=_s(g.get("icon"), "", 16), color=_col(g.get("color")),
                  progress=_n(g.get("progress"), 0, 0, 100), deadline=_date(g.get("deadline")))
             for g in items("goals")]
    checks = [dict(id=_id(c.get("id")), text=_s(c.get("text"), "Untitled") or "Untitled",
                   icon=_s(c.get("icon"), "", 16), color=_col(c.get("color")),
                   done=c["done"] if isinstance(c.get("done"), bool) else False)
              for c in items("checklist")]
    notes = [dict(id=_id(n.get("id")), title=_s(n.get("title"), "Untitled") or "Untitled",
                  icon=_s(n.get("icon"), "", 16), color=_col(n.get("color")),
                  body=_s(n.get("body"), "", 200000),
                  created=_s(n.get("created"), now_str(), 32), updated=_s(n.get("updated"), now_str(), 32))
             for n in items("notes")]
    ui = raw.get("ui") if isinstance(raw.get("ui"), dict) else {}
    return {"version": 1, "settings": s, "goals": goals, "checklist": checks, "notes": notes,
            "ui": {"tab": _n(ui.get("tab"), 0, 0, 2)}}


def write_json_atomic(path, data):
    """Write to a temp file in the same folder, fsync, then rename over the target."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=True, indent=1)   # ascii-escaped: any text is safe
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class Store(QObject):
    """Holds all data; touch() schedules a debounced atomic save, save_now() flushes."""
    error = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.warning = ""
        self.data = self._load()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self.save_now)

    @property
    def s(self):
        return self.data["settings"]

    def _load(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    data = sanitize(json.load(f))
                try:
                    shutil.copy2(DATA_FILE, DATA_FILE + ".bak")      # rolling safety copy
                except OSError:
                    pass
                return data
            except Exception as e:                                    # corrupt / unreadable
                stamp = time.strftime("%Y%m%d-%H%M%S")
                try:
                    os.replace(DATA_FILE, "%s.corrupt-%s" % (DATA_FILE, stamp))
                except OSError:
                    pass
                self.warning = ("Your data file could not be read (%s). It was kept as "
                                "data.json.corrupt-%s and a fresh file was started." % (e, stamp))
        return sanitize({})

    def touch(self, *_):
        self._timer.start()

    def save_now(self):
        self._timer.stop()
        try:
            write_json_atomic(DATA_FILE, self.data)
        except Exception as e:
            self.error.emit(str(e))

    def replace(self, data):
        self.data = data
        self.save_now()


# =============================================================================
# Windows integration: autostart, global hotkey
# =============================================================================
def autostart_cmd():
    if getattr(sys, "frozen", False):
        return '"%s"' % sys.executable
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    return '"%s" "%s"' % (exe, os.path.abspath(__file__))


def autostart_get():
    if not IS_WIN:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as k:
            winreg.QueryValueEx(k, APP)
            return True
    except OSError:
        return False


def autostart_set(on):
    if not IS_WIN:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, autostart_cmd())
            else:
                try:
                    winreg.DeleteValue(k, APP)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def parse_hotkey(text):
    """'Ctrl+Alt+S' -> (modifiers, virtual-key) or None if unsupported."""
    mods, key = 0x4000, None                       # MOD_NOREPEAT
    for part in [p.strip().lower() for p in text.split("+")]:
        if part in ("ctrl", "control"):
            mods |= 0x2
        elif part == "alt":
            mods |= 0x1
        elif part == "shift":
            mods |= 0x4
        elif part in ("meta", "win", "windows"):
            mods |= 0x8
        elif len(part) == 1 and part.isascii() and part.isalnum():
            key = ord(part.upper())
        elif re.fullmatch(r"f\d{1,2}", part) and 1 <= int(part[1:]) <= 24:
            key = 0x6F + int(part[1:])
        elif part == "space":
            key = 0x20
        else:
            return None
    if key is None or (mods & 0xF) == 0:
        return None
    return mods, key


class HotkeyFilter(QAbstractNativeEventFilter):
    """Receives WM_HOTKEY from the Windows message queue."""
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        try:
            if bytes(event_type) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                import ctypes.wintypes
                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    QTimer.singleShot(0, self.callback)
        except Exception:
            pass
        return False, 0


# =============================================================================
# Small reusable widgets
# =============================================================================
def swatch(hex_color):
    pm = QPixmap(14, 14)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(hex_color))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(1, 1, 12, 12, 3, 3)
    p.end()
    return QIcon(pm)


def place_popup(pop, anchor):
    """Show a popup under `anchor`, flipped/clamped so it stays on screen."""
    pop.adjustSize()
    g = anchor.mapToGlobal(QPoint(0, anchor.height() + 4))
    scr = QGuiApplication.screenAt(g) or QGuiApplication.primaryScreen()
    geo = scr.availableGeometry()
    x = max(geo.left(), min(g.x(), geo.right() - pop.width()))
    y = g.y()
    if y + pop.height() > geo.bottom():
        y = anchor.mapToGlobal(QPoint(0, 0)).y() - pop.height() - 4
    pop.move(x, max(geo.top(), y))
    pop.show()


class Smooth:
    """Animated mouse-wheel scrolling for any QAbstractScrollArea."""
    def __init__(self, area):
        self.bar = area.verticalScrollBar()
        self.bar.setSingleStep(24)
        self.anim = QPropertyAnimation(self.bar, b"value", area)
        self.anim.setDuration(170)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def wheel(self, e):
        pd = e.pixelDelta().y()
        if pd:                                           # precision touchpad: follow directly
            self.anim.stop()
            self.bar.setValue(self.bar.value() - pd)
            e.accept()
            return
        d = e.angleDelta().y()
        if not d:
            e.ignore()
            return
        running = self.anim.state() == QAbstractAnimation.State.Running
        cur = self.anim.endValue() if running else self.bar.value()
        tgt = int(max(self.bar.minimum(), min(self.bar.maximum(), cur - d * 0.75)))
        self.anim.stop()
        self.anim.setStartValue(self.bar.value())
        self.anim.setEndValue(tgt)
        self.anim.start()
        e.accept()


class SmoothArea(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._smooth = Smooth(self)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.viewport().setAutoFillBackground(False)

    def setWidget(self, w):
        super().setWidget(w)
        w.setAutoFillBackground(False)

    def wheelEvent(self, e):
        self._smooth.wheel(e)


class NoWheelSpin(QSpinBox):
    def wheelEvent(self, e):
        e.ignore()


class HotkeyEdit(QKeySequenceEdit):
    focused = pyqtSignal()
    blurred = pyqtSignal()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self.focused.emit()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.blurred.emit()


class AddBox(QLineEdit):
    """'Add new item' box: Enter submits, Esc clears."""
    submitted = pyqtSignal(str)

    def __init__(self, placeholder):
        super().__init__()
        self.setPlaceholderText(placeholder)
        self.setMaxLength(500)
        self.returnPressed.connect(self._go)

    def _go(self):
        t = self.text().strip()
        if t:
            self.submitted.emit(t)
            self.clear()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.clear()
            self.clearFocus()
            return
        super().keyPressEvent(e)


class _Edit(QLineEdit):
    cancelled = pyqtSignal()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            e.accept()
            return
        super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if e.reason() != Qt.FocusReason.PopupFocusReason:     # ignore the right-click menu
            self.cancelled.emit()


class _ClickLabel(QLabel):
    clicked = pyqtSignal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class InlineText(QWidget):
    """Click-to-edit text. The old text stays in the box until Enter; Esc / click-away cancels."""
    committed = pyqtSignal(str)

    def __init__(self, text="", placeholder="Untitled", bold=False, parent=None):
        super().__init__(parent)
        self._text, self._ph, self._editing = text, placeholder, False
        self.label = _ClickLabel()
        self.label.setWordWrap(True)
        self.label.setTextFormat(Qt.TextFormat.PlainText)        # symbols/HTML never interpreted
        self.label.setCursor(Qt.CursorShape.IBeamCursor)
        self.edit = _Edit()
        self.edit.setObjectName("rowedit")
        self.edit.setMaxLength(500)
        if bold:
            for w in (self.label, self.edit):
                f = w.font()
                f.setBold(True)
                w.setFont(f)
        self.lay = QStackedLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.addWidget(self.label)
        self.lay.addWidget(self.edit)
        self.label.clicked.connect(self.begin)
        self.edit.returnPressed.connect(self._commit)
        self.edit.cancelled.connect(self._finish)
        self.set_text(text)

    def set_text(self, t):
        self._text = t
        self.label.setText(t if t else self._ph)

    def set_done(self, done):
        f = self.label.font()
        f.setStrikeOut(done)
        self.label.setFont(f)
        self.label.setStyleSheet("color:%s;" % THEME["dim"] if done else "")

    def begin(self):
        if self._editing:
            return
        self._editing = True
        self.edit.setText(self._text)                  # pre-filled with the existing text
        self.lay.setCurrentWidget(self.edit)
        self.edit.setFocus()
        self.edit.deselect()
        self.edit.end(False)                           # caret at end, nothing selected
        QApplication.instance().installEventFilter(self)

    def _finish(self):
        if not self._editing:
            return False
        self._editing = False
        QApplication.instance().removeEventFilter(self)
        self.lay.setCurrentWidget(self.label)
        return True

    def _commit(self):
        txt = self.edit.text().strip()
        if self._finish() and txt and txt != self._text:
            self.set_text(txt)
            self.committed.emit(txt)

    def eventFilter(self, obj, ev):
        # clicking anywhere else inside the panel cancels the edit (old text is kept)
        if (ev.type() == QEvent.Type.MouseButtonPress and isinstance(obj, QWidget)
                and obj.window() is self.window() and obj is not self.edit
                and not self.edit.isAncestorOf(obj)):
            self._finish()
        return False


class CheckMark(QWidget):
    toggled = pyqtSignal()

    def __init__(self, checked=False):
        super().__init__()
        self.checked = checked
        self.setFixedSize(22, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(3, 3, -3, -3)
        if self.checked:
            p.setBrush(QColor(THEME["accent"]))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(r, 4, 4)
            p.setPen(QPen(QColor("#ffffff"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawLine(QPointF(r.left() + 3.5, r.center().y() + 0.5), QPointF(r.center().x() - 0.5, r.bottom() - 3.5))
            p.drawLine(QPointF(r.center().x() - 0.5, r.bottom() - 3.5), QPointF(r.right() - 3, r.top() + 3.5))
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(THEME["dim"]), 1.5))
            p.drawRoundedRect(r, 4, 4)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.checked = not self.checked
            self.update()
            self.toggled.emit()


class ProgressBar(QWidget):
    """Click or drag to set 0-100. Turns green at 100%."""
    changing = pyqtSignal(int)
    released = pyqtSignal()

    def __init__(self, value, color):
        super().__init__()
        self.v, self.color = value, color
        self.setFixedHeight(16)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, y = self.width(), 5
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(THEME["track"]))
        p.drawRoundedRect(0, y, w, 6, 3, 3)
        if self.v > 0:
            c = THEME["green"] if self.v >= 100 else (self.color or THEME["accent"])
            p.setBrush(QColor(c))
            p.drawRoundedRect(0, y, max(6, int(w * self.v / 100)), 6, 3, 3)

    def _set(self, x):
        w = max(1, self.width())
        v = 0 if x <= 3 else 100 if x >= w - 3 else int(round(x / w * 100))
        v = max(0, min(100, v))
        if v != self.v:
            self.v = v
            self.update()
            self.changing.emit(v)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._set(e.position().x())

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            self._set(e.position().x())

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.released.emit()


class EmojiPicker(QFrame):
    """Popup: searchable emoji grid + free text field for any emoji."""
    picked = pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("popup")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setFixedSize(332, 336)
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search emoji…")
        v.addWidget(self.search)
        self.grid = QListWidget()
        self.grid.setViewMode(QListView.ViewMode.IconMode)
        self.grid.setMovement(QListView.Movement.Static)
        self.grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.grid.setGridSize(QSize(38, 38))
        self.grid.setUniformItemSizes(True)
        self.grid.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.grid.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        f = QFont("Segoe UI Emoji")
        f.setPointSize(15)
        self.grid.setFont(f)
        for ch, kw in EMOJI:
            it = QListWidgetItem(ch)
            it.setData(Qt.ItemDataRole.UserRole, (ch + " " + kw).lower())
            it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addItem(it)
        v.addWidget(self.grid, 1)
        row = QHBoxLayout()
        self.custom = QLineEdit()
        self.custom.setPlaceholderText("Type or paste any emoji")
        self.custom.setMaxLength(16)
        use, none = QPushButton("Use"), QPushButton("None")
        row.addWidget(self.custom, 1)
        row.addWidget(use)
        row.addWidget(none)
        v.addLayout(row)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._first)
        self.grid.itemClicked.connect(lambda it: self._pick(it.text()))
        self.custom.returnPressed.connect(self._use_custom)
        use.clicked.connect(self._use_custom)
        none.clicked.connect(lambda: self._pick(""))

    def _filter(self, text):
        words = text.lower().split()
        for i in range(self.grid.count()):
            it = self.grid.item(i)
            key = it.data(Qt.ItemDataRole.UserRole)
            it.setHidden(not all(w in key for w in words))

    def _first(self):
        for i in range(self.grid.count()):
            if not self.grid.item(i).isHidden():
                self._pick(self.grid.item(i).text())
                return

    def _use_custom(self):
        t = self.custom.text().strip()
        if t:
            self._pick(t)

    def _pick(self, ch):
        self.picked.emit(ch)
        self.close()


class DatePopup(QFrame):
    picked = pyqtSignal(str)                      # "YYYY-MM-DD" or "" (clear)

    def __init__(self, parent, current):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("popup")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        v = QVBoxLayout(self)
        v.setContentsMargins(8, 8, 8, 8)
        self.cal = QCalendarWidget()
        self.cal.setGridVisible(False)
        self.cal.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.cal.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        d = QDate.fromString(current, "yyyy-MM-dd") if current else QDate.currentDate()
        self.cal.setSelectedDate(d if d.isValid() else QDate.currentDate())
        v.addWidget(self.cal)
        row = QHBoxLayout()
        today, clear = QPushButton("Today"), QPushButton("No deadline")
        row.addWidget(today)
        row.addWidget(clear)
        v.addLayout(row)
        self.cal.clicked.connect(lambda d: self._pick(d.toString("yyyy-MM-dd")))
        today.clicked.connect(lambda: self._pick(QDate.currentDate().toString("yyyy-MM-dd")))
        clear.clicked.connect(lambda: self._pick(""))

    def _pick(self, s):
        self.picked.emit(s)
        self.close()


class IconButton(QToolButton):
    """Shows an item's emoji; click opens the picker."""
    picked = pyqtSignal(str)

    def __init__(self, icon=""):
        super().__init__()
        self.setObjectName("iconbtn")
        self.setFixedSize(28, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Change icon")
        self.set_icon(icon)
        self.clicked.connect(self._open)

    def set_icon(self, ch):
        self.setText(ch if ch else "☺")
        self.setProperty("empty", not ch)
        self.style().unpolish(self)
        self.style().polish(self)

    def _open(self):
        pk = EmojiPicker(self.window())
        pk.picked.connect(self._on_pick)
        place_popup(pk, self)
        pk.search.setFocus()

    def _on_pick(self, ch):
        self.set_icon(ch)
        self.picked.emit(ch)


# =============================================================================
# Reorderable list of rows (unlimited items, smooth scroll, drag handle)
# =============================================================================
class Grip(QLabel):
    def __init__(self, row):
        super().__init__("⋮⋮")
        self.setObjectName("grip")
        self.row = row
        self.setFixedWidth(14)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip("Drag to reorder")

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.row.lst and self.row.lst.draggable:
            self.row.lst.drag_begin(self.row)

    def mouseReleaseEvent(self, e):
        if self.row.lst and self.row.dragging:
            self.row.lst.drag_end()


class Row(QFrame):
    """Base row: hover background, optional colour strip, context menu, drag state."""
    def __init__(self, item):
        super().__init__()
        self.setObjectName("row")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.item, self.lst, self.dragging = item, None, False

    def notify(self):
        if self.lst:
            self.lst.changed.emit()

    def on_delete(self):
        if self.lst:
            self.lst.remove(self.item)

    def on_color(self):
        self.update()

    def set_color(self, hex_color):
        self.item["color"] = hex_color
        self.on_color()
        self.notify()

    def mousePressEvent(self, e):
        e.accept()

    def contextMenuEvent(self, e):
        m = QMenu(self.window())
        cm = m.addMenu("Colour")
        for name, hx in COLORS:
            a = cm.addAction(swatch(hx), name)
            a.triggered.connect(lambda _=False, h=hx: self.set_color(h))
        cm.addAction("No colour").triggered.connect(lambda _=False: self.set_color(""))
        m.addSeparator()
        m.addAction("Delete").triggered.connect(lambda _=False: self.on_delete())
        m.exec(e.globalPos())

    def paintEvent(self, e):
        super().paintEvent(e)
        c = self.item.get("color")
        if c or self.dragging:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            if self.dragging:
                a = QColor(THEME["accent"])
                a.setAlpha(45)
                p.setBrush(a)
                p.drawRoundedRect(self.rect(), 8, 8)
            if c:
                p.setBrush(QColor(c))
                p.drawRoundedRect(0, 7, 3, max(4, self.height() - 14), 1.5, 1.5)


class ItemList(SmoothArea):
    """Vertical list of Rows built from a list of dicts. Mutates `items` in place."""
    changed = pyqtSignal()

    def __init__(self, make_row, empty_text):
        super().__init__()
        self.make_row, self.items, self.rows = make_row, [], []
        self.draggable, self._drag_row = True, None
        self.body = QWidget()
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(2, 2, 6, 10)
        self.lay.setSpacing(3)
        self.empty = QLabel(empty_text)
        self.empty.setObjectName("empty")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lay.addWidget(self.empty)
        self.lay.addStretch(1)
        self.setWidget(self.body)
        self.indicator = QFrame(self.body)
        self.indicator.setObjectName("dropline")
        self.indicator.hide()
        self.timer = QTimer(self)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self._drag_tick)

    def _mk(self, item):
        r = self.make_row(item)
        r.lst = self
        r.grip.setVisible(self.draggable)
        return r

    def rebuild(self):
        self.setUpdatesEnabled(False)
        try:
            for r in self.rows:
                self.lay.removeWidget(r)
                r.hide()
                r.deleteLater()
            self.rows = []
            for it in self.items:
                r = self._mk(it)
                self.lay.insertWidget(len(self.rows), r)
                self.rows.append(r)
            self.empty.setVisible(not self.items)
        finally:
            self.setUpdatesEnabled(True)

    def add(self, item):
        self.items.append(item)
        r = self._mk(item)
        self.lay.insertWidget(len(self.rows), r)
        self.rows.append(r)
        self.empty.hide()
        self.changed.emit()
        bar = self.verticalScrollBar()
        QTimer.singleShot(60, lambda: bar.setValue(bar.maximum()))

    def remove(self, item):
        for r in self.rows:
            if r.item is item:
                self.rows.remove(r)
                self.lay.removeWidget(r)
                r.hide()
                r.deleteLater()
                break
        for i, x in enumerate(self.items):
            if x is item:
                del self.items[i]
                break
        self.empty.setVisible(not self.items)
        self.changed.emit()

    # ---- drag to reorder -------------------------------------------------
    def drag_begin(self, row):
        self._drag_row = row
        row.dragging = True
        row.update()
        QApplication.setOverrideCursor(Qt.CursorShape.ClosedHandCursor)
        self.timer.start()
        self._drag_tick()

    def _target(self, gpos):
        y = self.body.mapFromGlobal(gpos).y()
        others = [r for r in self.rows if r is not self._drag_row]
        return sum(1 for r in others if r.geometry().center().y() < y), others

    def _drag_tick(self):
        if not self._drag_row:
            return
        g = QCursor.pos()
        vp_y = self.viewport().mapFromGlobal(g).y()
        bar = self.verticalScrollBar()
        if vp_y < 30:                                           # auto-scroll near edges
            bar.setValue(bar.value() - 14)
        elif vp_y > self.viewport().height() - 30:
            bar.setValue(bar.value() + 14)
        idx, others = self._target(g)
        if not others:
            self.indicator.hide()
            return
        y = others[idx].geometry().top() - 2 if idx < len(others) else others[-1].geometry().bottom() + 1
        self.indicator.setGeometry(0, y, self.body.width(), 2)
        self.indicator.show()
        self.indicator.raise_()

    def drag_end(self):
        row, self._drag_row = self._drag_row, None
        self.timer.stop()
        QApplication.restoreOverrideCursor()
        self.indicator.hide()
        if row is None:
            return
        row.dragging = False
        idx, _ = self._target(QCursor.pos())
        src = next((i for i, x in enumerate(self.items) if x is row.item), None)
        if src is None:
            return
        item = self.items.pop(src)
        self.items.insert(idx, item)
        if idx != src:
            self.rebuild()
            self.changed.emit()
        else:
            row.update()


# =============================================================================
# Goals
# =============================================================================
class GoalRow(Row):
    def __init__(self, g):
        super().__init__(g)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(6, 6, 4, 6)
        outer.setSpacing(4)
        self.grip = Grip(self)
        outer.addWidget(self.grip, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(5)
        top = QHBoxLayout()
        top.setSpacing(4)
        self.icon = IconButton(g["icon"])
        self.icon.picked.connect(self._icon)
        self.title = InlineText(g["title"])
        self.title.committed.connect(self._title)
        self.dl = QToolButton()
        self.dl.setObjectName("pill")
        self.dl.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dl.clicked.connect(self._deadline)
        x = QToolButton()
        x.setObjectName("xbtn")
        x.setText("✕")
        x.setToolTip("Delete")
        x.clicked.connect(lambda: self.on_delete())
        top.addWidget(self.icon)
        top.addWidget(self.title, 1)
        top.addWidget(self.dl)
        top.addWidget(x)
        bot = QHBoxLayout()
        bot.setContentsMargins(32, 0, 0, 0)
        self.bar = ProgressBar(g["progress"], g["color"])
        self.pct = QLabel("%d%%" % g["progress"])
        self.pct.setObjectName("dim")
        self.pct.setFixedWidth(36)
        self.pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        bot.addWidget(self.bar, 1)
        bot.addWidget(self.pct)
        col.addLayout(top)
        col.addLayout(bot)
        outer.addLayout(col, 1)
        self.bar.changing.connect(self._progress)
        self.bar.released.connect(self._released)
        self._dl_refresh()

    def _icon(self, ch):
        self.item["icon"] = ch
        self.notify()

    def _title(self, t):
        self.item["title"] = t
        self.notify()

    def _progress(self, v):
        self.item["progress"] = v
        self.pct.setText("%d%%" % v)

    def _released(self):
        self._dl_refresh()
        self.notify()

    def on_color(self):
        self.bar.color = self.item["color"]
        self.bar.update()
        self.update()

    def _deadline(self):
        pop = DatePopup(self.window(), self.item["deadline"])
        pop.picked.connect(self._set_deadline)
        place_popup(pop, self.dl)

    def _set_deadline(self, s):
        self.item["deadline"] = s
        self._dl_refresh()
        self.notify()

    def _dl_refresh(self):
        s, state = self.item["deadline"], ""
        d = QDate.fromString(s, "yyyy-MM-dd") if s else QDate()
        if not d.isValid():
            self.dl.setText("📅 +")
            self.dl.setToolTip("Set a deadline")
        else:
            n = QDate.currentDate().daysTo(d)
            tail = "today" if n == 0 else ("%dd left" % n if n > 0 else "%dd late" % -n)
            self.dl.setText("%s · %s" % (d.toString("d MMM"), tail))
            self.dl.setToolTip("Deadline " + d.toString("d MMM yyyy"))
            if self.item["progress"] < 100:
                state = "overdue" if n < 0 else "soon" if n <= 3 else ""
        self.dl.setProperty("state", state)
        self.dl.style().unpolish(self.dl)
        self.dl.style().polish(self.dl)


class GoalsPage(QWidget):
    def __init__(self, store):
        super().__init__()
        self.store = store
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.add = AddBox("Add a goal and press Enter")
        v.addWidget(self.add)
        self.count = QLabel()
        self.count.setObjectName("dim")
        v.addWidget(self.count)
        self.lst = ItemList(GoalRow, "No goals yet.\nAdd your first goal above.")
        v.addWidget(self.lst, 1)
        self.add.submitted.connect(lambda t: self.lst.add(
            dict(id=new_id(), title=t, icon="🎯", color="", progress=0, deadline="")))
        self.lst.changed.connect(self._count)

    def refresh(self):
        self.lst.items = self.store.data["goals"]
        self.lst.rebuild()
        self._count()

    def _count(self):
        g = self.store.data["goals"]
        self.count.setText("%d goals · %d complete" % (len(g), sum(1 for x in g if x["progress"] >= 100)))


# =============================================================================
# Checklist
# =============================================================================
class CheckRow(Row):
    def __init__(self, c):
        super().__init__(c)
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 5, 4, 5)
        h.setSpacing(4)
        self.grip = Grip(self)
        self.mark = CheckMark(c["done"])
        self.icon = IconButton(c["icon"])
        self.text = InlineText(c["text"])
        x = QToolButton()
        x.setObjectName("xbtn")
        x.setText("✕")
        x.setToolTip("Delete")
        h.addWidget(self.grip)
        h.addWidget(self.mark, 0, Qt.AlignmentFlag.AlignTop)
        h.addWidget(self.icon)
        h.addWidget(self.text, 1)
        h.addWidget(x)
        self.text.set_done(c["done"])
        self.mark.toggled.connect(self._toggle)
        self.icon.picked.connect(self._icon)
        self.text.committed.connect(self._text)
        x.clicked.connect(lambda: self.on_delete())

    def _toggle(self):
        self.item["done"] = self.mark.checked
        self.text.set_done(self.mark.checked)
        self.notify()

    def _icon(self, ch):
        self.item["icon"] = ch
        self.notify()

    def _text(self, t):
        self.item["text"] = t
        self.notify()


class ChecklistPage(QWidget):
    def __init__(self, store):
        super().__init__()
        self.store = store
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.add = AddBox("Add an item and press Enter")
        v.addWidget(self.add)
        top = QHBoxLayout()
        self.count = QLabel()
        self.count.setObjectName("dim")
        self.clear_btn = QPushButton("Clear done")
        top.addWidget(self.count, 1)
        top.addWidget(self.clear_btn)
        v.addLayout(top)
        self.lst = ItemList(CheckRow, "Nothing here yet.\nAdd your first item above.")
        v.addWidget(self.lst, 1)
        self.add.submitted.connect(lambda t: self.lst.add(
            dict(id=new_id(), text=t, icon="", color="", done=False)))
        self.clear_btn.clicked.connect(self._clear_done)
        self.lst.changed.connect(self._count)

    def refresh(self):
        self.lst.items = self.store.data["checklist"]
        self.lst.rebuild()
        self._count()

    def _count(self):
        items = self.store.data["checklist"]
        d = sum(1 for i in items if i["done"])
        self.count.setText("Done %d/%d" % (d, len(items)))
        self.clear_btn.setEnabled(d > 0)

    def _clear_done(self):
        items = self.store.data["checklist"]
        items[:] = [i for i in items if not i["done"]]
        self.lst.rebuild()
        self.lst.changed.emit()


# =============================================================================
# Notes: Notion-style plain-text editor
# =============================================================================
LIST_RE = re.compile(r"^(• |☐ |☑ |┃ |(\d+)\. )")
PREFIX_ONLY_RE = re.compile(r"^(• |☐ |☑ |┃ |\d+\. |#{1,3} )$")
SHORTCUTS = {"-": "• ", "*": "• ", "[]": "☐ ", "[ ]": "☐ ", "[x]": "☑ ", ">": "┃ "}
DIVIDER = "─" * 22
SLASH_ITEMS = [("Heading 1", "h1", "h1 heading title big"), ("Heading 2", "h2", "h2 heading subtitle"),
               ("Bullet list", "bullet", "bullet list unordered"), ("Numbered list", "num", "numbered list ordered"),
               ("To-do", "todo", "todo task checkbox check"), ("Quote", "quote", "quote blockquote"),
               ("Divider", "divider", "divider line rule hr"), ("Date", "date", "date today")]


class NoteHighlighter(QSyntaxHighlighter):
    """Styles headings, bullets, to-dos (done = struck through), quotes and dividers."""
    @staticmethod
    def _fmt(color=None, bold=False, italic=False, strike=False, size=None):
        f = QTextCharFormat()
        if color:
            f.setForeground(QColor(color))
        if bold:
            f.setFontWeight(QFont.Weight.Bold.value)
        if italic:
            f.setFontItalic(True)
        if strike:
            f.setFontStrikeOut(True)
        if size:
            f.setFontPointSize(size)
        return f

    def highlightBlock(self, text):
        T, F = THEME, self._fmt
        m = re.match(r"^(#{1,3}) ", text)
        if m:
            n = len(m.group(1))
            size = {1: 17, 2: 14.5, 3: 12.5}[n]
            self.setFormat(0, len(text), F(bold=True, size=size))
            self.setFormat(0, n + 1, F(T["dim"], bold=True, size=size))
        elif text.startswith("☑ "):
            self.setFormat(0, 2, F(T["green"], bold=True))
            self.setFormat(2, len(text) - 2, F(T["dim"], strike=True))
        elif text.startswith("☐ "):
            self.setFormat(0, 2, F(T["accent"], bold=True))
        elif text.startswith("• "):
            self.setFormat(0, 2, F(T["accent"], bold=True))
        elif text.startswith("┃ "):
            self.setFormat(0, 2, F(T["accent"], bold=True))
            self.setFormat(2, len(text) - 2, F(T["dim"], italic=True))
        elif re.match(r"^\d+\. ", text):
            self.setFormat(0, text.index(" "), F(T["accent"], bold=True))
        elif text and set(text) == {"─"}:
            self.setFormat(0, len(text), F(T["dim"]))


class SlashMenu(QListWidget):
    """Floating command list shown after typing '/'. Never takes keyboard focus."""
    def __init__(self, editor):
        super().__init__(editor)
        self.setWindowFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setObjectName("slash")
        self.setFixedWidth(210)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for title, key, kw in SLASH_ITEMS:
            it = QListWidgetItem(title)
            it.setData(Qt.ItemDataRole.UserRole, key)
            it.setData(Qt.ItemDataRole.UserRole + 1, kw)
            it.setSizeHint(QSize(0, 28))
            self.addItem(it)

    def visible_items(self):
        return [self.item(i) for i in range(self.count()) if not self.item(i).isHidden()]

    def filter(self, token):
        for i in range(self.count()):
            it = self.item(i)
            it.setHidden(token not in it.data(Qt.ItemDataRole.UserRole + 1))
        vis = self.visible_items()
        if vis:
            self.setCurrentItem(vis[0])
        return len(vis)

    def step(self, d):
        vis = self.visible_items()
        if vis:
            cur = self.currentItem()
            i = vis.index(cur) if cur in vis else 0
            self.setCurrentItem(vis[(i + d) % len(vis)])

    def show_at(self, gpoint):
        self.setFixedHeight(min(len(self.visible_items()), 8) * 28 + 12)
        scr = QGuiApplication.screenAt(gpoint) or QGuiApplication.primaryScreen()
        geo = scr.availableGeometry()
        x = max(geo.left(), min(gpoint.x(), geo.right() - self.width()))
        y = gpoint.y() + 4
        if y + self.height() > geo.bottom():
            y = gpoint.y() - self.height() - 24
        self.move(x, y)
        self.show()


class NoteEditor(QTextEdit):
    """Plain-text block editor with Markdown shortcuts, list continuation and a '/' menu."""
    def __init__(self):
        super().__init__()
        self.setObjectName("editor")
        self.setAcceptRichText(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setPlaceholderText("Type '/' for commands, or just start writing…")
        self.document().setDocumentMargin(6)
        self.hl = NoteHighlighter(self.document())
        self._smooth = Smooth(self)
        self.menu = SlashMenu(self)
        self.menu.itemClicked.connect(lambda _: self._apply_slash())
        self.slash_pos = -1

    # -- basics --
    def wheelEvent(self, e):
        self._smooth.wheel(e)

    def insertFromMimeData(self, source):
        self.insertPlainText(source.text())                     # always paste as plain text

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self._close_slash()

    def _close_slash(self):
        self.slash_pos = -1
        self.menu.hide()

    # -- to-do click toggle --
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            pt = e.position().toPoint()
            blk = self.cursorForPosition(pt).block()
            if blk.text()[:2] in ("☐ ", "☑ "):
                c0, c1 = QTextCursor(blk), QTextCursor(blk)
                c1.setPosition(blk.position() + 1)
                if self.cursorRect(c0).x() - 6 <= pt.x() <= self.cursorRect(c1).x() + 2:
                    ed = QTextCursor(blk)
                    ed.beginEditBlock()
                    ed.setPosition(blk.position())
                    ed.setPosition(blk.position() + 1, QTextCursor.MoveMode.KeepAnchor)
                    ed.insertText("☑" if blk.text()[0] == "☐" else "☐")
                    ed.endEditBlock()
                    e.accept()
                    return
        super().mousePressEvent(e)

    # -- keyboard --
    def keyPressEvent(self, e):
        k, mods = e.key(), e.modifiers()
        if self.menu.isVisible():
            if k == Qt.Key.Key_Down:
                self.menu.step(1)
                return
            if k == Qt.Key.Key_Up:
                self.menu.step(-1)
                return
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
                self._apply_slash()
                return
            if k == Qt.Key.Key_Escape:
                self._close_slash()
                return
        plain = not (mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier))
        if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (mods & Qt.KeyboardModifier.ShiftModifier):
            if self._on_enter():
                return
        elif k == Qt.Key.Key_Space and plain:
            if self._on_space():
                return
        elif k == Qt.Key.Key_Backspace and plain:
            if self._on_backspace():
                return
        super().keyPressEvent(e)
        if e.text() == "/":
            self._maybe_open_slash()
        elif self.menu.isVisible():
            self._update_slash()

    def _on_space(self):
        c = self.textCursor()
        if c.hasSelection():
            return False
        before = c.block().text()[:c.positionInBlock()]
        glyph = SHORTCUTS.get(before)
        if glyph is None:
            return False
        c.beginEditBlock()
        c.setPosition(c.block().position(), QTextCursor.MoveMode.KeepAnchor)
        c.insertText(glyph)
        c.endEditBlock()
        self.setTextCursor(c)
        return True

    def _on_backspace(self):
        c = self.textCursor()
        text = c.block().text()
        if not c.hasSelection() and PREFIX_ONLY_RE.match(text) and c.positionInBlock() == len(text):
            c.beginEditBlock()
            c.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            c.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            c.removeSelectedText()
            c.endEditBlock()
            self.setTextCursor(c)
            return True
        return False

    def _on_enter(self):
        c = self.textCursor()
        if c.hasSelection():
            return False
        text = c.block().text()
        if text.strip() == "---":                                # "---" + Enter => divider
            c.beginEditBlock()
            c.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            c.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            c.insertText(DIVIDER)
            c.insertBlock()
            c.endEditBlock()
            self.setTextCursor(c)
            return True
        m = LIST_RE.match(text)
        if not m:
            return False
        prefix = m.group(0)
        if text[len(prefix):].strip() == "":                     # Enter on an empty item exits the list
            c.beginEditBlock()
            c.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            c.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            c.removeSelectedText()
            c.endEditBlock()
            self.setTextCursor(c)
            return True
        if c.positionInBlock() < len(prefix):
            return False
        if m.group(2):
            nxt = "%d. " % (int(m.group(2)) + 1)
        elif prefix in ("☐ ", "☑ "):
            nxt = "☐ "
        else:
            nxt = prefix
        c.beginEditBlock()
        c.insertBlock()
        c.insertText(nxt)
        c.endEditBlock()
        self.setTextCursor(c)
        self.ensureCursorVisible()
        return True

    # -- slash menu --
    def _maybe_open_slash(self):
        c = self.textCursor()
        text, i = c.block().text(), c.positionInBlock() - 1
        if i == 0 or (i > 0 and text[i - 1].isspace()):
            self.slash_pos = c.position() - 1
            self.menu.filter("")
            self._show_menu()

    def _show_menu(self):
        r = self.cursorRect()
        self.menu.show_at(self.viewport().mapToGlobal(r.bottomLeft()))

    def _update_slash(self):
        c = self.textCursor()
        if self.slash_pos < 0 or c.position() <= self.slash_pos:
            self._close_slash()
            return
        t = QTextCursor(self.document())
        t.setPosition(self.slash_pos)
        t.setPosition(c.position(), QTextCursor.MoveMode.KeepAnchor)
        s = t.selectedText()
        if not s.startswith("/") or any(ch.isspace() or ch == "\u2029" for ch in s):
            self._close_slash()
            return
        if self.menu.filter(s[1:].lower()) == 0:
            self._close_slash()
            return
        self._show_menu()

    def _set_prefix(self, prefix):
        c = self.textCursor()
        c.beginEditBlock()
        text = c.block().text()
        m = re.match(r"^(#{1,3} |• |☐ |☑ |┃ |\d+\. )", text)
        c.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        if m:
            c.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, len(m.group(0)))
            c.removeSelectedText()
        c.insertText(prefix)
        c.endEditBlock()

    def _apply_slash(self):
        it = self.menu.currentItem()
        if it is None or self.slash_pos < 0:
            self._close_slash()
            return
        key = it.data(Qt.ItemDataRole.UserRole)
        c = self.textCursor()
        c.beginEditBlock()
        r = QTextCursor(self.document())                         # remove "/token"
        r.setPosition(self.slash_pos)
        r.setPosition(c.position(), QTextCursor.MoveMode.KeepAnchor)
        r.removeSelectedText()
        c.endEditBlock()
        self._close_slash()
        prefixes = {"h1": "# ", "h2": "## ", "bullet": "• ", "num": "1. ", "todo": "☐ ", "quote": "┃ "}
        if key in prefixes:
            self._set_prefix(prefixes[key])
        elif key == "date":
            self.insertPlainText(QDate.currentDate().toString("d MMM yyyy"))
        elif key == "divider":
            c = self.textCursor()
            c.beginEditBlock()
            if c.block().text().strip() == "":
                c.movePosition(QTextCursor.MoveOperation.StartOfBlock)
                c.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
                c.insertText(DIVIDER)
            else:
                c.movePosition(QTextCursor.MoveOperation.EndOfBlock)
                c.insertBlock()
                c.insertText(DIVIDER)
            c.insertBlock()
            c.endEditBlock()
            self.setTextCursor(c)
        self.setFocus()
        self.ensureCursorVisible()


def snippet(body):
    for line in body.splitlines():
        t = re.sub(r"^(#{1,3} |[•☐☑┃] |\d+\. )", "", line.strip())
        if t and set(t) != {"─"}:
            return t[:70]
    return ""


class NoteRow(Row):
    def __init__(self, note, page):
        super().__init__(note)
        self.page = page
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 4, 6)
        h.setSpacing(4)
        self.grip = Grip(self)
        self.icon = IconButton(note["icon"])
        self.icon.picked.connect(self._icon)
        col = QVBoxLayout()
        col.setSpacing(1)
        t = QLabel(note["title"] or "Untitled")
        t.setObjectName("notetitle")
        sn = QLabel(snippet(note["body"]))
        sn.setObjectName("dim")
        for lb in (t, sn):
            lb.setTextFormat(Qt.TextFormat.PlainText)
            lb.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        col.addWidget(t)
        col.addWidget(sn)
        x = QToolButton()
        x.setObjectName("xbtn")
        x.setText("✕")
        x.setToolTip("Delete note")
        x.clicked.connect(lambda: self.on_delete())
        h.addWidget(self.grip)
        h.addWidget(self.icon)
        h.addLayout(col, 1)
        h.addWidget(x)

    def _icon(self, ch):
        self.item["icon"] = ch
        self.notify()

    def on_delete(self):
        self.page.delete_note(self.item)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.page.open_note(self.item)


class NotesPage(QWidget):
    changed = pyqtSignal()

    def __init__(self, store):
        super().__init__()
        self.store, self.cur = store, None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)
        # list view
        lv = QWidget()
        v = QVBoxLayout(lv)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search notes…")
        new = QPushButton("＋ New")
        top.addWidget(self.search, 1)
        top.addWidget(new)
        v.addLayout(top)
        self.lst = ItemList(lambda n: NoteRow(n, self), "No notes yet.\nClick “＋ New” to start one.")
        v.addWidget(self.lst, 1)
        self.stack.addWidget(lv)
        # editor view
        ev = QWidget()
        e = QVBoxLayout(ev)
        e.setContentsMargins(0, 0, 0, 0)
        e.setSpacing(6)
        bar = QHBoxLayout()
        back = QToolButton()
        back.setText("←")
        back.setToolTip("Back to notes")
        self.icon = IconButton("")
        self.title = InlineText("", "Untitled", bold=True)
        dele = QToolButton()
        dele.setObjectName("xbtn")
        dele.setText("🗑")
        dele.setToolTip("Delete note")
        bar.addWidget(back)
        bar.addWidget(self.icon)
        bar.addWidget(self.title, 1)
        bar.addWidget(dele)
        e.addLayout(bar)
        self.editor = NoteEditor()
        e.addWidget(self.editor, 1)
        self.stack.addWidget(ev)
        # wiring
        new.clicked.connect(self.new_note)
        back.clicked.connect(self.close_note)
        dele.clicked.connect(lambda: self.cur and self.delete_note(self.cur))
        self.search.textChanged.connect(lambda _: self.refresh())
        self.icon.picked.connect(self._icon)
        self.title.committed.connect(self._title)
        self.editor.textChanged.connect(self._body)

    def refresh(self):
        notes = self.store.data["notes"]
        if self.cur is not None and not any(n is self.cur for n in notes):
            self.cur = None
            self.stack.setCurrentIndex(0)
        q = self.search.text().strip().lower()
        if q:
            self.lst.items = [n for n in notes if q in n["title"].lower() or q in n["body"].lower()]
            self.lst.draggable = False                 # reordering only makes sense unfiltered
        else:
            self.lst.items = notes
            self.lst.draggable = True
        self.lst.rebuild()
        self.editor.hl.rehighlight()

    def new_note(self):
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        n = dict(id=new_id(), title="Untitled", icon="📝", color="", body="", created=now_str(), updated=now_str())
        self.store.data["notes"].insert(0, n)
        self.changed.emit()
        self.refresh()
        self.open_note(n)

    def open_note(self, n):
        self.cur = n
        self.title.set_text(n["title"])
        self.icon.set_icon(n["icon"])
        self.editor.blockSignals(True)
        self.editor.setPlainText(n["body"])
        self.editor.blockSignals(False)
        c = self.editor.textCursor()
        c.movePosition(QTextCursor.MoveOperation.End)
        self.editor.setTextCursor(c)
        self.stack.setCurrentIndex(1)
        self.editor.setFocus()

    def close_note(self):
        self.cur = None
        self.stack.setCurrentIndex(0)
        self.refresh()

    def delete_note(self, n):
        if n["body"].strip():
            with self.window().busy():
                ans = QMessageBox.question(self.window(), "Delete note", "Delete “%s”?" % (n["title"] or "Untitled"))
            if ans != QMessageBox.StandardButton.Yes:
                return
        notes = self.store.data["notes"]
        for i, x in enumerate(notes):
            if x is n:
                del notes[i]
                break
        self.changed.emit()
        self.refresh()

    def _icon(self, ch):
        if self.cur:
            self.cur["icon"] = ch
            self.changed.emit()

    def _title(self, t):
        if self.cur:
            self.cur["title"] = t
            self.changed.emit()

    def _body(self):
        if self.cur:
            self.cur["body"] = self.editor.toPlainText()[:200000]
            self.cur["updated"] = now_str()
            self.changed.emit()


# =============================================================================
# Settings page
# =============================================================================
class SettingsPage(SmoothArea):
    changed = pyqtSignal(str)

    def __init__(self, win):
        super().__init__()
        self.win, self.store = win, win.store
        body = QWidget()
        self.col = QVBoxLayout(body)
        self.col.setContentsMargins(2, 2, 8, 12)
        self.col.setSpacing(12)
        self.setWidget(body)
        st = self.store.s
        h = QLabel("SETTINGS")
        h.setObjectName("h")
        self.col.addWidget(h)
        self.sp = {}
        for key, label, lo, hi, step, suf, hint in (
                ("show_delay", "Show delay", 0, 3000, 10, " ms", "How long the mouse must hover before the panel opens."),
                ("hide_delay", "Hide delay", 0, 5000, 50, " ms", "How long after the mouse leaves before it slides away."),
                ("anim_ms", "Animation time", 60, 800, 10, " ms", "Slide animation duration."),
                ("panel_width", "Panel width", 260, 700, 10, " px", "Limited automatically on narrow / portrait screens.")):
            w = NoWheelSpin()
            w.setRange(lo, hi)
            w.setSingleStep(step)
            w.setSuffix(suf)
            w.setFixedWidth(100)
            w.setValue(st[key])
            w.valueChanged.connect(lambda v, k=key: self._set(k, v))
            self.sp[key] = w
            self._row(label, w, hint)
        self.hk = HotkeyEdit()
        self.hk.setFixedWidth(150)
        self.hk.setKeySequence(QKeySequence(st["hotkey"]))
        self.hk_status = QLabel("Click the box, then press the new combination.")
        self.hk_status.setObjectName("dim")
        self.hk_status.setWordWrap(True)
        self._row("Global hotkey", self.hk, "")
        self.col.addWidget(self.hk_status)
        self.hk.focused.connect(self.win.unregister_hotkey)
        self.hk.editingFinished.connect(self._hotkey_done)
        self.hk.blurred.connect(self._hotkey_blur)
        self.edge = QCheckBox("Open when the mouse pushes against the left screen edge")
        self.edge.setChecked(st["edge_trigger"])
        self.edge.toggled.connect(lambda v: self._set("edge_trigger", v))
        self.col.addWidget(self.edge)
        self.auto = QCheckBox("Start SideBar when Windows starts")
        self.auto.setChecked(autostart_get())
        self.auto.setEnabled(IS_WIN)
        self.auto.toggled.connect(self._autostart)
        self.col.addWidget(self.auto)
        h2 = QLabel("DATA")
        h2.setObjectName("h")
        self.col.addWidget(h2)
        row = QHBoxLayout()
        ex, im, op = QPushButton("Export…"), QPushButton("Import…"), QPushButton("Open folder")
        for b in (ex, im, op):
            row.addWidget(b)
        self.col.addLayout(row)
        path = QLabel(DATA_FILE)
        path.setObjectName("dim")
        path.setWordWrap(True)
        path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.col.addWidget(path)
        self.col.addStretch(1)
        ex.clicked.connect(self.win.export_data)
        im.clicked.connect(self.win.import_data)
        op.clicked.connect(lambda: os.startfile(DATA_DIR) if IS_WIN else None)

    def _row(self, label, widget, hint):
        r = QVBoxLayout()
        r.setSpacing(3)
        top = QHBoxLayout()
        top.addWidget(QLabel(label), 1)
        top.addWidget(widget)
        r.addLayout(top)
        if hint:
            hl = QLabel(hint)
            hl.setObjectName("dim")
            hl.setWordWrap(True)
            r.addWidget(hl)
        self.col.addLayout(r)

    def refresh(self):
        st = self.store.s
        for k, w in self.sp.items():
            w.blockSignals(True)
            w.setValue(st[k])
            w.blockSignals(False)
        self.edge.blockSignals(True)
        self.edge.setChecked(st["edge_trigger"])
        self.edge.blockSignals(False)
        self.hk.setKeySequence(QKeySequence(st["hotkey"]))

    def _set(self, key, value):
        self.store.s[key] = value
        self.changed.emit(key)

    def _autostart(self, on):
        if not autostart_set(on):
            self.auto.blockSignals(True)
            self.auto.setChecked(not on)
            self.auto.blockSignals(False)

    def _hotkey_done(self):
        txt = self.hk.keySequence().toString(QKeySequence.SequenceFormat.PortableText).split(",")[0].strip()
        if not txt:
            return
        if parse_hotkey(txt) is None:
            self.hk_status.setText("Not supported. Use Ctrl/Alt/Shift/Win plus a letter, digit or F-key.")
            return
        old = self.store.s["hotkey"]
        if self.win.register_hotkey(txt):
            self.store.s["hotkey"] = txt
            self.hk_status.setText("Hotkey set to %s." % txt)
            self.changed.emit("hotkey")
        else:
            self.win.register_hotkey(old)
            self.hk_status.setText("%s could not be registered (already used by another app?)." % txt)

    def _hotkey_blur(self):
        self._hotkey_done()
        self.hk.setKeySequence(QKeySequence(self.store.s["hotkey"]))
        self.win.register_hotkey(self.store.s["hotkey"])


# =============================================================================
# The sidebar window
# =============================================================================
class Handle(QWidget):
    """The slim always-visible strip with a grip. Click = pin / unpin."""
    clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.pinned = False
        self.setFixedWidth(HANDLE_W)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click to pin / unpin")

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(THEME["accent"] if self.pinned else THEME["dim"]))
        cy = self.height() / 2
        for i in (-1, 0, 1):
            for dx in (3.2, 6.6):
                p.drawEllipse(QPointF(dx, cy + i * 7), 1.1, 1.1)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()


def make_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#529cca"))
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setBrush(QColor("#ffffff"))
    p.drawRoundedRect(13, 13, 17, 38, 5, 5)
    a = QColor("#ffffff")
    a.setAlpha(120)
    p.setBrush(a)
    p.drawRoundedRect(35, 13, 16, 38, 5, 5)
    p.end()
    return QIcon(pm)


class SideBar(QWidget):
    def __init__(self, store):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.store = store
        self.setWindowTitle(APP)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._open, self.pinned = False, bool(store.s["pinned"])
        self._hot_since = self._away_since = None
        self._need_leave, self._busy, self._hk_active = False, 0, False
        self._x_open = self._x_closed = self._y = 0
        self.edge_rect = QGuiApplication.primaryScreen().geometry()
        self.anim = QPropertyAnimation(self, b"pos", self)

        THEME.clear()
        THEME.update(THEMES[store.s["theme"]])
        QApplication.instance().setPalette(make_palette())
        QApplication.instance().setStyleSheet(build_qss())

        # ---- layout ----
        root = QFrame()
        root.setObjectName("root")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)
        hl = QHBoxLayout(root)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        panel = QWidget()
        v = QVBoxLayout(panel)
        v.setContentsMargins(12, 12, 8, 10)
        v.setSpacing(8)
        head = QHBoxLayout()
        title = QLabel("SideBar")
        title.setObjectName("title")
        head.addWidget(title)
        head.addStretch(1)
        self.btn_theme = self._tool("🌙", "Toggle light / dark")
        self.btn_settings = self._tool("⚙", "Settings")
        self.btn_pin = self._tool("📌", "Keep open (pin)")
        self.btn_pin.setCheckable(True)
        for b in (self.btn_theme, self.btn_settings, self.btn_pin):
            head.addWidget(b)
        v.addLayout(head)
        tabs = QHBoxLayout()
        tabs.setSpacing(4)
        self.tab_group = QButtonGroup(self)
        for i, label in enumerate(("🎯 Goals", "✅ Checklist", "📝 Notes")):
            b = QPushButton(label)
            b.setObjectName("tab")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.tab_group.addButton(b, i)
            tabs.addWidget(b, 1)
        v.addLayout(tabs)
        self.stack = QStackedWidget()
        self.goals, self.checks = GoalsPage(store), ChecklistPage(store)
        self.notes, self.settings = NotesPage(store), SettingsPage(self)
        for pg in (self.goals, self.checks, self.notes, self.settings):
            self.stack.addWidget(pg)
        v.addWidget(self.stack, 1)
        self.handle = Handle()
        hl.addWidget(panel, 1)
        hl.addWidget(self.handle)

        # ---- wiring ----
        self.tab_group.idClicked.connect(self.set_tab)
        self.btn_theme.clicked.connect(self.toggle_theme)
        self.btn_settings.clicked.connect(self.toggle_settings)
        self.btn_pin.clicked.connect(self.set_pinned)
        self.handle.clicked.connect(lambda: self.set_pinned(not self.pinned))
        for lst in (self.goals.lst, self.checks.lst, self.notes.lst):
            lst.changed.connect(store.touch)
        self.notes.changed.connect(store.touch)
        self.settings.changed.connect(self.on_setting)
        store.error.connect(lambda m: self.tray.showMessage(APP, "Could not save: " + m,
                                                            QSystemTrayIcon.MessageIcon.Warning, 5000))

        self.refresh_all()
        self.set_tab(store.data["ui"]["tab"])
        self._update_theme_ui()
        self.set_pinned(self.pinned, startup=True)

        # ---- tray ----
        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip(APP)
        self.tray_menu = QMenu()
        self.tray_menu.addAction("Show / hide sidebar").triggered.connect(lambda _=False: self.toggle_visible())
        self.a_pin = self.tray_menu.addAction("Keep open (pin)")
        self.a_pin.setCheckable(True)
        self.a_pin.setChecked(self.pinned)
        self.a_pin.triggered.connect(lambda c=False: self.set_pinned(c))
        self.tray_menu.addAction("Settings").triggered.connect(lambda _=False: self.open_settings())
        self.tray_menu.addSeparator()
        self.tray_menu.addAction("Quit SideBar").triggered.connect(lambda _=False: self.quit_app())
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(lambda r: self.toggle_visible()
                                    if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.show()

        # ---- geometry / screens ----
        self._rl = QTimer(self)
        self._rl.setSingleShot(True)
        self._rl.setInterval(120)
        self._rl.timeout.connect(self.relayout)
        self._hook_screens()
        self.relayout()
        if self._open:
            self.move(self._x_open, self._y)
        self.show()

        # ---- hover poll (cheap: one cursor read every 50 ms) ----
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self._poll)
        self.timer.start()

        # ---- global hotkey ----
        self.hk_filter = HotkeyFilter(self.toggle_visible)
        if IS_WIN:
            QApplication.instance().installNativeEventFilter(self.hk_filter)
            if not self.register_hotkey(store.s["hotkey"]):
                self.tray.showMessage(APP, "Hotkey %s is unavailable (used by another app). "
                                           "Change it in Settings." % store.s["hotkey"],
                                      QSystemTrayIcon.MessageIcon.Warning, 6000)
        if store.warning:
            self.tray.showMessage(APP, store.warning, QSystemTrayIcon.MessageIcon.Warning, 8000)

    # ---- small helpers ----
    @staticmethod
    def _tool(text, tip):
        b = QToolButton()
        b.setText(text)
        b.setToolTip(tip)
        b.setFixedSize(28, 28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        return b

    @contextmanager
    def busy(self):
        """Keep the panel open while a native/modal dialog is showing."""
        self._busy += 1
        try:
            yield
        finally:
            self._busy -= 1

    # ---- tabs / theme / settings ----
    def set_tab(self, i):
        self.tab_group.button(i).setChecked(True)
        self.stack.setCurrentIndex(i)
        self.store.data["ui"]["tab"] = i
        self.store.touch()

    def toggle_settings(self):
        if self.stack.currentIndex() == 3:
            self.set_tab(self.store.data["ui"]["tab"])
        else:
            self.open_settings()

    def open_settings(self):
        self.stack.setCurrentIndex(3)
        for b in self.tab_group.buttons():
            b.setChecked(False)
        self.set_pinned(True) if not self._open else None
        self.set_open(True)

    def _update_theme_ui(self):
        self.btn_theme.setText("☀" if self.store.s["theme"] == "dark" else "🌙")
        self.handle.update()

    def apply_theme(self):
        THEME.clear()
        THEME.update(THEMES[self.store.s["theme"]])
        app = QApplication.instance()
        app.setPalette(make_palette())
        app.setStyleSheet(build_qss())
        self._update_theme_ui()

    def toggle_theme(self):
        s = self.store.s
        s["theme"] = "light" if s["theme"] == "dark" else "dark"
        self.apply_theme()
        self.refresh_all()
        self.store.touch()

    def refresh_all(self):
        self.goals.refresh()
        self.checks.refresh()
        self.notes.refresh()
        self.settings.refresh()

    def on_setting(self, key):
        if key == "panel_width":
            self.relayout()
        self.store.touch()

    # ---- pin / open / close ----
    def set_pinned(self, v, startup=False):
        self.pinned = bool(v)
        self.store.s["pinned"] = self.pinned
        self.store.touch()
        self.btn_pin.blockSignals(True)
        self.btn_pin.setChecked(self.pinned)
        self.btn_pin.blockSignals(False)
        self.handle.pinned = self.pinned
        self.handle.update()
        if hasattr(self, "a_pin"):
            self.a_pin.setChecked(self.pinned)
        if self.pinned:
            if startup:
                self._open = True               # start already open; position is set in relayout
            else:
                self.set_open(True)

    def set_open(self, want):
        if want == self._open and self.anim.state() != QAbstractAnimation.State.Running:
            return
        self._open = want
        x = self._x_open if want else self._x_closed
        self.anim.stop()
        self.anim.setDuration(self.store.s["anim_ms"])
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic if want else QEasingCurve.Type.InCubic)
        self.anim.setStartValue(self.pos())
        self.anim.setEndValue(QPoint(x, self._y))
        self.anim.start()
        if want:
            self.raise_()
        else:
            fw = QApplication.focusWidget()
            if fw is not None and self.isAncestorOf(fw):
                fw.clearFocus()
            self.store.save_now()

    def toggle_visible(self):
        """Hotkey / tray click: open (pinned) or close completely."""
        if self._open:
            self.set_pinned(False)
            self.set_open(False)
            self._need_leave = True           # don't instantly re-open while the mouse is still here
        else:
            self.set_pinned(True)
            self.raise_()
            self.activateWindow()

    def keep_open(self):
        """True while the user is interacting, so the panel must not slide away."""
        if self.pinned or self._busy:
            return True
        if QApplication.activePopupWidget() is not None or QApplication.activeModalWidget() is not None:
            return True
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            return True                        # dragging a row, selecting text, moving a slider...
        fw = QApplication.focusWidget()
        if (fw is not None and self.isAncestorOf(fw) and self.isActiveWindow()
                and isinstance(fw, (QLineEdit, QTextEdit, QKeySequenceEdit))):
            return True                        # typing / editing
        return False

    def _poll(self):
        s, now = self.store.s, time.monotonic()
        pos = QCursor.pos()
        hot = self.geometry().contains(pos)
        if not hot and s["edge_trigger"]:
            e = self.edge_rect
            hot = (e.left() <= pos.x() <= e.left() + 1 and self._y <= pos.y() < self._y + self.height())
        if self._need_leave:
            if hot:
                return
            self._need_leave = False
        if hot:
            if self._hot_since is None:
                self._hot_since = now
        else:
            self._hot_since = None
        if not self._open:
            if (hot and self._hot_since is not None and now - self._hot_since >= s["show_delay"] / 1000.0
                    and QApplication.mouseButtons() == Qt.MouseButton.NoButton):
                self.set_open(True)
        else:
            if hot or self.keep_open():
                self._away_since = None
            elif self._away_since is None:
                self._away_since = now
            elif now - self._away_since >= s["hide_delay"] / 1000.0:
                self._away_since = None
                self.set_open(False)

    # ---- geometry: docked left, full work-area height, adapts to screen changes ----
    def relayout(self):
        scr = QGuiApplication.primaryScreen()
        a = scr.availableGeometry()
        portrait = a.height() > a.width()
        cap = int(a.width() * (0.62 if portrait else 0.42))
        pw = max(260, min(self.store.s["panel_width"], cap))
        self.anim.stop()
        self.setFixedSize(pw + HANDLE_W, a.height())
        self._x_open, self._x_closed, self._y = a.left(), a.left() - pw, a.top()
        self.edge_rect = scr.geometry()
        self.move(self._x_open if self._open else self._x_closed, self._y)

    def _hook_screens(self):
        app = QGuiApplication.instance()
        for s in app.screens():
            self._hook(s)
        app.screenAdded.connect(lambda s: (self._hook(s), self._rl.start()))
        app.screenRemoved.connect(lambda s: self._rl.start())
        app.primaryScreenChanged.connect(lambda s: self._rl.start())

    def _hook(self, s):
        for sig in (s.geometryChanged, s.availableGeometryChanged, s.orientationChanged,
                    s.logicalDotsPerInchChanged):
            sig.connect(lambda *a: self._rl.start())

    # ---- global hotkey ----
    def register_hotkey(self, text):
        if not IS_WIN:
            return False
        parsed = parse_hotkey(text)
        if not parsed:
            return False
        u = ctypes.windll.user32
        if self._hk_active:
            u.UnregisterHotKey(None, HOTKEY_ID)
            self._hk_active = False
        if u.RegisterHotKey(None, HOTKEY_ID, parsed[0], parsed[1]):
            self._hk_active = True
        return self._hk_active

    def unregister_hotkey(self):
        if IS_WIN and self._hk_active:
            ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
            self._hk_active = False

    # ---- export / import / quit ----
    def export_data(self):
        with self.busy():
            default = os.path.join(os.path.expanduser("~"), "SideBar-backup-%s.json" % time.strftime("%Y%m%d"))
            path, _ = QFileDialog.getSaveFileName(self, "Export SideBar data", default, "JSON (*.json)")
            if not path:
                return
            try:
                write_json_atomic(path, self.store.data)
                QMessageBox.information(self, "Export", "Saved to:\n" + path)
            except Exception as e:
                QMessageBox.warning(self, "Export failed", str(e))

    def import_data(self):
        with self.busy():
            path, _ = QFileDialog.getOpenFileName(self, "Import SideBar data", "", "JSON (*.json)")
            if not path:
                return
            try:
                with open(path, "r", encoding="utf-8") as f:
                    new = sanitize(json.load(f))
            except Exception as e:
                QMessageBox.warning(self, "Import failed", "This file could not be read:\n%s" % e)
                return
            ans = QMessageBox.question(
                self, "Import", "This replaces all current goals, checklist items, notes and settings.\n"
                                "A copy of the current data is kept as data.json.bak. Continue?")
            if ans != QMessageBox.StandardButton.Yes:
                return
            self.store.save_now()
            try:
                shutil.copy2(DATA_FILE, DATA_FILE + ".bak")
            except OSError:
                pass
            self.store.replace(new)
            self.apply_theme()
            self.refresh_all()
            self.relayout()
            self.register_hotkey(self.store.s["hotkey"])
            self.set_tab(self.store.data["ui"]["tab"])

    def quit_app(self):
        self.store.save_now()
        self.unregister_hotkey()
        self.tray.hide()
        QApplication.instance().quit()


# =============================================================================
# Entry point
# =============================================================================
def _log_exception(exc_type, exc, tb):
    import traceback
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write("--- %s ---\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"),
                                          "".join(traceback.format_exception(exc_type, exc, tb))))
    except OSError:
        pass
    sys.__excepthook__(exc_type, exc, tb)


def main():
    sys.excepthook = _log_exception                   # pythonw has no console: log errors to a file
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName(APP)
    app.setQuitOnLastWindowClosed(False)

    lock = QLockFile(os.path.join(tempfile.gettempdir(), "SideBar.lock"))   # single instance
    if not lock.tryLock(100):
        return 0

    store = Store()
    win = SideBar(store)
    app.aboutToQuit.connect(store.save_now)
    code = app.exec()
    store.save_now()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())
