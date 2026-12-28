"""Packs and computation, on made-up mods: nothing of the game is needed. python check_project.py"""
import json, os, re, struct, sys, tempfile, unittest, zipfile
from pathlib import Path
HOME = tempfile.TemporaryDirectory(); os.environ['STYLEWEAVE_HOME'] = HOME.name; sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
from styleweave import config, lamp, language, makeup, mod, skin, tex, textures, updates
D = Path(HOME.name); BASE = skin.BODIES['Bibo+'][3]


def plain_material(value=lamp.BODY, more=((0x11111111, 1.5),)):
    """A made-up skin material: two textures, one key, a few constants, one sampler."""
    names = b'chara/a_base.tex\0chara/a_norm.tex\0skin.shpk\0'; names += b'\0' * (-len(names) % 4); values = b''.join(struct.pack('<f', v) for _, v in more); table = b''.join(struct.pack('<IHH', a, 4 * i, 4) for i, (a, _) in enumerate(more))
    body = struct.pack('<IHHHHBBBB', 0x1030000, 0, 0, len(names), names.index(b'skin.shpk'), 2, 0, 0, 4) + struct.pack('<4H', 0, 0, names.index(b'chara/a_norm'), 0) + names + b'\0' * 4
    return body + struct.pack('<4HI', len(values), 1, len(more), 1, 0) + struct.pack('<II', lamp.TYPE, value) + table + struct.pack('<IIBBBB', 0x115306BE, 0, 0, 0, 0, 0) + values
def pack(name, version, files):
    f = D / name; group = dict(Name='Colour', Type='Single', DefaultSettings=0, Priority=0, Options=[dict(Name='Red', Files={k: v.replace('/', '\\') for k, (v, _) in files.items()}), dict(Name='None', Files={})]); base = dict(Files={}, Manipulations=[])
    with zipfile.ZipFile(f, 'w') as z:
        for v, b in files.values(): z.writestr(v, b)
        meta = dict(FileVersion=version, Name='Made up')
        if version == 4: z.writestr('meta.json', json.dumps({**meta, 'DefaultData': base, 'Groups': [group]}))
        else: z.writestr('meta.json', json.dumps(meta)); z.writestr('default_mod.json', json.dumps(base)); z.writestr('group_001_colour.json', json.dumps(group))
    return f


class Packs(unittest.TestCase):
    def setUp(self): self.addCleanup(language.choose, language.code()); language.choose('en')
    def test_read_add_write(self):
        who, files = next(iter(BASE.items())); hair = 'chara/human/c0201/obj/hair/h0009/model/c0201h0009_hir.mdl'
        for version in (3, 4):
            m = mod.Mod(pack(f'v{version}.pmp', version, {files['base']: ('a/skin.tex', b'skin'), hair: ('a/hair.mdl', b'hair'), 'chara/common/texture/decal_face/_decal_3.tex': ('a/paint.tex', b'paint')})); c = m.contents(); self.assertEqual((c['hair'], c['tattoo'], len(c['paint'])), ({9: {'0201'}}, {('Bibo+', who)}, 1))
            m.groups[0]['Options'][0]['Files']['chara/new.tex'] = m.put(b'new', 'new.tex'); out = D / f'out{version}.pmp'; m.write(out, 'Again'); r = mod.Mod(out); self.assertEqual((r.version, r.title, r.first('chara/new.tex'), r.first(hair)), (version, 'Again', b'new', b'hair')); self.assertEqual([o['Name'] for o in r.groups[0]['Options']], ['Red', 'None'])
            with self.assertRaisesRegex(ValueError, 'already exists'): m.write(out)
        self.assertFalse(list(D.glob('*.partial')))
    def test_not_a_pack(self):
        f = D / 'no.zip'
        with zipfile.ZipFile(f, 'w') as z: z.writestr('a.txt', 'a')
        with self.assertRaisesRegex(ValueError, 'not a Penumbra pack'): mod.Mod(f)


class Skins(unittest.TestCase):
    def setUp(self): rng = np.random.default_rng(1); self.old = np.full((256, 256, 4), (170, 140, 120, 255), 'u1'); self.own = np.full((256, 256, 4), (120, 90, 80, 255), 'u1'); self.new = self.old.copy(); self.new[96:160, 96:160, :3] = 20; y, x = (np.mgrid[0:64, 0:64] + .5) / 64; self.at = np.dstack([x, y]).astype('f4'); self.all = np.ones((64, 64), 'f4')
    def carry(self, *a, **k): return makeup.carry(*a, self.at, self.all, **k)
    def test_only_the_drawing(self):
        """The new body keeps its own skin, and gets the ink."""
        r = self.carry(self.new, self.old, self.own); n = r.shape[0] // 8; self.assertLess(np.abs(r[:2 * n, :2 * n, :3].astype(int) - (120, 90, 80)).max(), 3); self.assertLess(r[4 * n - n // 2:4 * n + n // 2, 4 * n - n // 2:4 * n + n // 2, :3].max(), 40)
    def test_strength(self): a, b = (self.carry(self.new, self.old, self.own, strength=s) for s in (1., .5)); n = a.shape[0] // 2; self.assertLess(a[n, n, 0], b[n, n, 0]); self.assertLess(b[n, n, 0], 120)
    def test_whole(self): r = self.carry(self.new, self.old, self.own, whole=True); self.assertLess(np.abs(r[4, 4, :3].astype(int) - (170, 140, 120)).max(), 3)
    def test_another_gloss_is_not_a_drawing(self):
        """A mod whose skin shines in its own way: this must not spread to the whole new body."""
        new = self.new.copy(); new[..., :3] = np.clip(new[..., :3].astype(int) + (15, -60, -110), 0, 255); old, only = skin.base_of(new, [self.old], 'mask', makeup.drawn(self.new, self.old)); self.assertIsNotNone(only); r = self.carry(new, old, self.own, only=only); n = r.shape[0] // 8; self.assertLess(np.abs(r[:2 * n, :2 * n, :3].astype(int) - (120, 90, 80)).max(), 3)
        self.assertIsNone(skin.base_of(self.old, [self.old], 'mask')[1])
    def test_texture(self): y, x = np.mgrid[0:64, 0:64]; a = np.stack([x * 4, y * 4, 255 - x * 2, np.full_like(x, 255)], -1).astype('u1'); self.assertLess(np.abs(np.asarray(textures.decode(tex.tex(a), 4096)).astype(int) - a).mean(), 4)


class Light(unittest.TestCase):
    def test_light(self):
        a = plain_material(); self.assertEqual(lamp.Material(a).write()[6:], a[6:]); self.assertTrue(lamp.is_skin(a)); self.assertIsNone(lamp.light(a)); colour = struct.pack('<3f', 5.5, 1.5, 0); b = lamp.lit(a, colour); self.assertEqual(lamp.light(b), colour); m = lamp.Material(b); self.assertEqual(m.constants[0x11111111], struct.pack('<f', 1.5)); self.assertEqual(m.samplers_raw, lamp.Material(a).samplers_raw); self.assertEqual(struct.unpack_from('<H', b, 4)[0], len(b)); self.assertEqual(textures.material(b)[0], 'skin.shpk')
    def test_fur_keeps_its_patterns(self): self.assertFalse(lamp.can_shine(plain_material(0x12345678))); self.assertTrue(lamp.can_shine(plain_material()))


class Version(unittest.TestCase):
    def test_notes_of_this_version(self):
        """Every version has its patch notes in the three languages, shown by GitHub on its page, and its place in the changelog and in the application sheet."""
        d = Path(__file__).parent; s = (d / 'packaging' / 'release_notes.md').read_text(encoding='utf-8'); self.assertEqual(s.splitlines()[0], f'# Patch notes · {config.VERSION}'); self.assertIsNotNone(updates.version_key(config.VERSION))
        for l in ('English', 'Français', 'Deutsch'): self.assertIn('\n- ', s.split(f'\n## {l}\n')[1].split('\n## ')[0], l)
        self.assertIn(f'version="{config.VERSION.replace("-", "~")}"', (d / 'packaging' / 'io.github.rootcaster.Styleweave.metainfo.xml').read_text(encoding='utf-8'))
        c = (d / 'CHANGELOG.md').read_text(encoding='utf-8'); self.assertEqual(re.findall(r'(?m)^## \[(\d[^]]*)\]', c)[0], config.VERSION); self.assertIn(f'\n[{config.VERSION}]: ', c)


if __name__ == '__main__': unittest.main()
