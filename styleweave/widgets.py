"""Pieces of every window: buttons, columns, background work, messages, colours."""
import errno, json, re, sys, threading, time, traceback, zlib
from html import escape
from pathlib import Path
from zipfile import BadZipFile, ZipFile
import numpy as np
from PySide6.QtCore import QEvent, QFile, QLibraryInfo, QLocale, QSize, QStandardPaths, Qt, QThread, QTimer, QTranslator, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPalette, QColor, QPixmap, QSurfaceFormat, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget)
from . import help_text, config, bodies, geo, illustrations, language, own, tools, project, renderer, trims, updates
from .updates import NAME
from .phrases import phrase
from .texts import TEXTS
from .bodies import menu_order
from .language import LANGUAGES, txt
from .viewer import RUB, Viewer
from .eta import Estimate, duration
COLOURS = [(.78, .40, .39), (.36, .56, .77), (.85, .70, .34), (.47, .68, .49), (.63, .49, .74), (.85, .57, .34), (.42, .68, .70), (.72, .55, .45)]; SKIN = (.89, .76, .68)
STYLE = Path(__file__).with_name(f'{NAME.lower()}.qss').read_text(encoding='utf-8')


class Cancelled(Exception): pass


DAMAGED = BadZipFile, zlib.error, EOFError, NotImplementedError, json.JSONDecodeError, UnicodeDecodeError
def reason(e):
    """What to tell the user about an error, in the language of the interface."""
    if isinstance(e, DAMAGED): return txt('This file cannot be read: it is damaged, incomplete or not a mod. Download it again, then try once more.')
    if isinstance(e, FileNotFoundError) and e.filename: return txt('This file no longer exists: {file_path}', file_path=e.filename)
    if isinstance(e, OSError) and e.errno in (errno.ENOSPC, errno.EDQUOT): return txt('The disk is full. Free some space, then try again.')
    if isinstance(e, OSError) and e.filename and (isinstance(e, PermissionError) or e.errno == errno.EROFS): return txt('Access to this file or folder is denied: {file_path}', file_path=Path(e.filename).parent if str(e.filename).endswith('.tmp') else e.filename)       # .tmp: the name used while writing says nothing to the user
    return str(e) if isinstance(e, (ValueError, OSError)) else txt('An unexpected problem occurred.')


class Job(QThread):
    """Background work. The function receives the job itself: job(text) reports progress, job.tick() stops here if the user cancelled."""
    completed = Signal(object); failed = Signal(str, str); said = Signal(str); stopped = Signal()
    def __init__(self, f, can_cancel=False): super().__init__(); self.f = f; self.can_cancel = can_cancel; self.cancelled = False
    def __call__(self, t): self.tick(); self.said.emit(t)
    def tick(self):
        if self.can_cancel and self.cancelled: raise Cancelled
    def run(self):
        try: r = self.f(self)
        except Cancelled: self.stopped.emit()
        except Exception as e: self.failed.emit(reason(e), traceback.format_exc())
        else: self.completed.emit(r)


def make_button(t, f=None, primary=False, help_text=''):
    b = QPushButton(txt(t) if t in TEXTS else t); b.setObjectName('p' if primary else ''); b.setToolTip(txt(help_text) if help_text else '')
    if f: b.clicked.connect(lambda *_: f())
    return b
def label(t, title='', folded=True): l = QLabel(txt(t) if t in TEXTS else t); l.setObjectName(title); l.setWordWrap(folded); return l
def column(*w, margin=0, gap=8):
    l = QVBoxLayout(); l.setContentsMargins(*(margin,) * 4); l.setSpacing(gap)
    for x in w: l.addLayout(x) if isinstance(x, (QVBoxLayout, QHBoxLayout, QGridLayout)) else l.addStretch(1) if x is None else l.addWidget(x)
    return l
def row(*w): l = QHBoxLayout(); [l.addStretch(1) if x is None else l.addLayout(x) if isinstance(x, (QVBoxLayout, QHBoxLayout)) else l.addWidget(x) for x in w]; return l
def row_widget(*w): x = page(row(*w)); x.layout().setContentsMargins(0, 0, 0, 0); return x
def page(l): w = QWidget(); w.setLayout(l); return w
def empty(l):
    while l.count():
        i = l.takeAt(0)
        if i.widget(): i.widget().hide(); i.widget().deleteLater()
        elif i.layout(): empty(i.layout())


def version_text():
    """0.2.0 is shown as “Version 0.2.0”, and 1.0.0-beta.3 as “Version 1.0.0 · Beta 3”."""
    number, _, stage = config.VERSION.partition('-'); stage, _, n = stage.partition('.')
    return txt('Version {number}', number=number) + (f" · {dict(alpha='Alpha', beta=txt('Beta'), rc='RC')[stage]} {n}" if stage else '')


class EnglishTexts(QTranslator):
    def translate(self, tr_context, source, precision=None, n=-1): return source.replace('%n', str(n)) if source else ''
    def isEmpty(self): return False


def translate_qt(a):
    """Standard Qt buttons (Save, Cancel...) and number format in the chosen language."""
    l = QLocale(language.code()); QLocale.setDefault(l)
    if getattr(a, 'translation', None): a.removeTranslator(a.translation)
    a.translation = t = (EnglishTexts if language.code() == 'en' else QTranslator)(a)       # in English, hide the system translation
    if language.code() == 'en' or t.load(l, 'qtbase', '_', QLibraryInfo.path(QLibraryInfo.TranslationsPath)): a.installTranslator(t)


def application(lang=None):
    QSurfaceFormat.setDefaultFormat(renderer.format_gl()); a = QApplication(sys.argv[:1]); a.setApplicationName(NAME); a.setApplicationVersion(config.VERSION); a.setDesktopFileName(f'io.github.rootcaster.{NAME}' if getattr(sys, 'frozen', False) else f'local-{NAME.lower()}'); a.setWindowIcon(QIcon(str(Path(__file__).with_name(f'{NAME.lower()}.svg')))); language.choose(lang or config.read_data().get('language') or language.system_language()); translate_qt(a); a.setStyle('Fusion'); a.styleHints().setColorScheme(Qt.ColorScheme.Dark); window, base, highlight, boxes = own.PALETTE; q = QPalette(QColor(window))
    for r, c in ((QPalette.Window, window), (QPalette.WindowText, '#efeffa'), (QPalette.Base, base), (QPalette.Text, '#efeffa'), (QPalette.Button, base), (QPalette.ButtonText, '#efeffa'), (QPalette.ToolTipBase, base), (QPalette.ToolTipText, '#efeffa'), (QPalette.Highlight, highlight)): q.setColor(r, QColor(c))
    a.setPalette(q)
    if boxes: q.setColor(QPalette.Window, QColor(boxes)); a.setPalette(q, 'QCheckBox')       # Fusion draws the outline of the boxes from this colour: an empty box must be visible
    a.setStyleSheet(STYLE); return a
