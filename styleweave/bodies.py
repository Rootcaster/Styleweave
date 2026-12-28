"""Folders of the user, and names that the shared window expects."""
from pathlib import Path
from . import config, sqpack
from .language import txt
PLACES = JEWELS = ()       # no garment here


def ready():
    d = config.read_data(); r = bool(d.get('game_dir') and d.get('mods'))
    if r: use_game(d['game_dir'])
    return r
def use_game(folder): sqpack.ROOT = str(folder).rstrip('/\\') + '/game/sqpack/ffxiv/'
def mods(): return config.read_data().get('mods') or ''
def run_setup(mods, game_dir, say=print):
    if not (Path(game_dir or '-') / 'game/sqpack/ffxiv').is_dir(): raise ValueError(txt('The game folder is not the right one. Choose the folder that contains “game” and “boot”.'))
    if not mods or not Path(mods).is_dir(): raise ValueError(txt('Your Penumbra mod folder was not found. Choose it in the settings.'))
    use_game(game_dir); return 0


def menu_order(names): return list(names)
