"""The mod that is open, as the shared library expects it."""
from zipfile import ZipFile
from . import mod
from .mod import FOLDER, carriers, norm
from .language import txt
NAMES = {}


def packs_inside(f):
    """Packs in a .zip, without unpacking anything. [None]: the .zip is itself a pack."""
    with ZipFile(f) as z: return [None] if 'meta.json' in {norm(n) for n in z.namelist()} else mod.packs_in(z)


class Pack(mod.Mod):
    def __init__(self, path, member=None):
        super().__init__(path, member); self.pack_path = str(path); self.internal = member; self.found = self.contents()
        if not (self.found['hair'] or self.found['makeup'] or self.found['tattoo']): raise ValueError(txt('Face paints already work for every race: there is nothing to convert in this mod.') if self.found['paint'] else txt('This mod contains no hairstyle, no makeup and no tattoo that {name} knows.', name='Styleweave'))
