"""Interface language. English is the language of the code; texts.py gives French and German."""
import os
from .texts import TEXTS
LANGUAGES = {'en': 'English', 'fr': 'Français', 'de': 'Deutsch'}
_code = 'en'; MISSING = set()


def choose(c): global _code; _code = c if c in LANGUAGES else 'en'; return _code
def code(): return _code


def system_language():
    """Computer language, otherwise English."""
    try:
        from PySide6.QtCore import QLocale
        choices = QLocale.system().uiLanguages()
    except ImportError:
        choices = []
    primary = next(iter(choices), '') or os.getenv('LC_ALL') or os.getenv('LC_MESSAGES') or os.getenv('LANG', '')
    code = primary.lower().replace('_', '-').split('-')[0].split('.')[0]
    return code if code in LANGUAGES else 'en'


def txt(t, **k):
    """Translate an English text; {name} is replaced by k['name']."""
    if t and t not in TEXTS: MISSING.add(t)
    elif t and _code != 'en': t = TEXTS[t][_code == 'de']
    return t.format(**k) if k else t
