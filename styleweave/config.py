"""User folders and settings."""
import json, os, re, sys, tempfile
from pathlib import Path
VERSION = '0.3.0'
CONTACT = 'https://github.com/Rootcaster/Styleweave/issues/new?template={model}.yml&version={version}'


def _base():
    if os.name == 'nt': return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData/Local') / 'Styleweave'
    if sys.platform == 'darwin': return Path.home() / 'Library/Application Support/Styleweave'
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'styleweave'


BASE = Path(os.environ.get('STYLEWEAVE_HOME') or _base())
DATA = BASE / 'app_data'; PROJECTS = BASE / 'projects'; SETTINGS = BASE / 'settings.json'


def read_data():
    try: d = json.loads(SETTINGS.read_text(encoding='utf-8'))
    except (OSError, ValueError): return {}
    return d if isinstance(d, dict) else {}


def write_whole(file_path, how):
    """Write a file under another name, then put it in place: it is complete or absent, even with two windows open. how: called with the open file."""
    f = Path(file_path); h, tmp = tempfile.mkstemp('.tmp', dir=f.parent)
    try:
        with os.fdopen(h, 'wb') as o: how(o)
        os.replace(tmp, f)
    finally: Path(tmp).unlink(missing_ok=True)


def write_data(**kw):
    BASE.mkdir(parents=True, exist_ok=True); d = {**read_data(), **kw}
    write_whole(SETTINGS, lambda o: o.write(json.dumps(d, ensure_ascii=False, indent=2).encode())); return d


def _native(p):
    """Windows path written by the game under Wine -> Linux path."""
    if not p or os.name == 'nt': return p
    p = p.replace('\\', '/'); return p[2:] if re.match(r'[Zz]:/', p) else p


def _launchers():
    h = Path.home()
    if os.name == 'nt': return [Path(os.environ.get('APPDATA') or h / 'AppData/Roaming') / 'XIVLauncher']
    return [h / '.xlcore', h / '.var/app/dev.goats.xivlauncher/.xlcore', h / 'Library/Application Support/XIV on Mac']


def guess_folders():
    """Find the mod folder (Penumbra setting) and the game folder (launcher setting, then the usual places)."""
    r = read_data(); mods = [r.get('mods')]; game_dir = [r.get('game_dir')]
    for l in _launchers():
        for f in ('Penumbra/config/penumbra.json', 'Penumbra.json'):       # current location, then the old one
            try: mods.append(_native(json.loads((l / 'pluginConfigs' / f).read_text(encoding='utf-8-sig')).get('ModDirectory')))
            except (OSError, ValueError, AttributeError): pass
        try: game_dir.append(json.loads((l / 'launcherConfigV3.json').read_text(encoding='utf-8-sig')).get('GamePath'))
        except (OSError, ValueError, AttributeError): pass
        try: game_dir += [m[1].strip() for m in re.finditer(r'(?m)^GamePath=(.+)$', (l / 'launcher.ini').read_text(encoding='utf-8'))]
        except (OSError, ValueError): pass
        game_dir.append(l / 'ffxiv')
    game_dir += ['C:/Program Files (x86)/SquareEnix/FINAL FANTASY XIV - A Realm Reborn', 'C:/Program Files (x86)/Steam/steamapps/common/FINAL FANTASY XIV Online', Path.home() / '.local/share/Steam/steamapps/common/FINAL FANTASY XIV Online']
    def ok(l, f):
        for x in l:
            try:
                if x and f(Path(x)).is_dir(): return str(x)
            except OSError: pass
        return ''
    return ok(mods, lambda p: p), ok(game_dir, lambda p: p / 'game/sqpack/ffxiv')


def remember(**kw):
    """Small habits, such as the last folder: if they cannot be written, the work goes on without them."""
    try: return write_data(**kw)
    except OSError: return {**read_data(), **kw}
