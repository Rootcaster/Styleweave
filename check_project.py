"""Packs and computation, on made-up mods: nothing of the game is needed. python check_project.py"""
import json, os, re, struct, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
HOME = tempfile.TemporaryDirectory(); os.environ['STYLEWEAVE_HOME'] = HOME.name; sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
from styleweave import config, dye, hair, lamp, language, makeup, mdl, mod, project, retouch, skin, tex, textures, updates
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


def piece(P, T, bones, W):
    """A made-up mesh. W: weights, one column per name of bones."""
    n = len(P); m = mdl.Mesh('/mt_c0801h0009_hir_a.mtrl', mdl.STD_DECL, mdl.STD_STRD, [bytes(n * s) for s in mdl.STD_STRD], n, T, bones, [(0, len(T), ['atr_top'])]); m.set(0, np.asarray(P, float)); m.set_weights(bones, np.asarray(W, float)); return m
def band(at, radius, height, bones, w, tall=2, n=16):
    """A tube around the line that goes up from at."""
    a = np.arange(n) * 2 * np.pi / n; P = np.concatenate([np.c_[np.cos(a) * radius, np.full(n, height * k / (tall - 1)), np.sin(a) * radius] for k in range(tall)]) + at; i, j = np.arange(n), (np.arange(n) + 1) % n; T = np.concatenate([np.concatenate([np.c_[i, j, i + n], np.c_[j, j + n, i + n]]) + n * k for k in range(tall - 1)]); return P, T, np.tile(w, (len(P), 1))
class Ears(unittest.TestCase):
    """The ears of the Miqo'te leave with what was planted around them; the strands stay."""
    BONES = ['j_kao', 'j_mimi_l']; AT = np.array([.06, 1.5, 0])
    def join(self, *l):
        n = np.cumsum([0] + [len(p) for p, _, _ in l]); return piece(np.concatenate([p for p, _, _ in l]), np.concatenate([t + k for (_, t, _), k in zip(l, n)]), self.BONES, np.concatenate([w for *_, w in l]))
    def test_ears(self):
        ear, tuft, sleeve, strand = band(self.AT, .01, .06, 0, (.2, .8), 4), band(self.AT + (.015, 0, 0), .002, .012, 0, (.7, .3)), band(self.AT, .02, .03, 0, (1, 0)), band(self.AT - (0, .3, 0), .004, .31, 0, (.8, .2), 8); m = self.join(ear, tuft, sleeve, strand)
        self.assertEqual(int(hair.ears(m).sum()), len(ear[1])); r, = hair.without_ears([m]); self.assertEqual(len(r.tris), len(strand[1])); self.assertEqual(r.vc, len(strand[0])); self.assertNotIn('j_mimi_l', r.bones); np.testing.assert_allclose(r.weights().sum(1), 1, atol=.01)
        self.assertEqual(hair.without_ears([self.join(ear)]), [])
    def test_no_ears(self): m = self.join(band(self.AT, .02, .1, 0, (1, 0))); self.assertIs(hair.without_ears([m])[0], m)
    def test_source(self):
        """A version made without these ears comes first, except for the Miqo'te."""
        p = project.Project.__new__(project.Project); p.edits, p.pos = [], 0; i = project.Item('hair', 'hair:9', ['0801', '1401'], [], 9); self.assertEqual([p.source(i, t) for t in ('1201', '0201', '0701')], ['1401', '1401', '0801']); p.edits, p.pos = [dict(plan={'hair:9': dict(no_ears=False)})], 1; self.assertEqual(p.source(i, '1201'), '0801')


class Corrections(unittest.TestCase):
    """Corrections made by hand: exact, the same on both sides when it is asked for, and without effect elsewhere."""
    def setUp(self): a, b = (band((x, 1.5, 0), .004, .1, 0, (1, 0), 11) for x in (.06, -.06)); self.parts = [(p, t) for p, t, _ in (a, b)]; self.hair = retouch.Hair(self.parts, '0201')
    def test_drag(self):
        o = dict(tool='drag', at=[.06, 1.5, 0], r=.05, amount=[.01, 0, 0]); d = self.hair.replay([o])[0] - self.hair.P; n = len(self.parts[0][0]); self.assertGreater(d[:n, 0].max(), .009); self.assertEqual(np.abs(d[n:]).max(), 0); self.assertEqual(np.abs(d[self.hair.P[:, 1] > 1.551]).max(), 0)
        d = self.hair.replay([{**o, 'mirror': True}])[0] - self.hair.P; self.assertAlmostEqual(d[:n, 0].max(), -d[n:, 0].min(), 6)
    def test_strand(self): _, k = self.hair.replay([dict(tool='lock', at=[.06, 1.55, 0])]); self.assertEqual(int(k.sum()), len(self.parts[1][1]))
    def test_order(self):
        """Replayed after a JSON file, in the same order, they give the same hair."""
        l = [dict(tool='move', amount=[0, 5, 0]), dict(tool='turn', amount=[0, 20, 0], at=[.06, 1.5, 0], r=.1, mirror=True), dict(tool='smooth', path=[[.06, 1.5, 0], [.06, 1.55, 0]], r=.02, amount=60)]; np.testing.assert_array_equal(self.hair.replay(l)[0], self.hair.replay(json.loads(json.dumps(l)))[0])
    def test_drawing(self):
        """On a flat skin, a spot goes where it is asked and the rest stays."""
        g = np.linspace(0, 1, 33); u, v = (x.ravel() for x in np.meshgrid(g, g)); i = np.arange(32 * 33).reshape(32, 33)[:, :-1].ravel(); T = np.concatenate([np.c_[i, i + 33, i + 1], np.c_[i + 1, i + 33, i + 34]]); body = dict(P=np.c_[(u - .5) * .2, (.5 - v) * .2, u * 0], T=T, UV=np.c_[u, v], W=np.ones((len(u), 1)), bones=['j_kao']); own = np.full((128, 128, 4), 120, 'u1'); done = own.copy(); done[60:68, 60:68, :3] = (200, 10, 10)
        r = retouch.redraw(done, own, retouch.slide(body, [dict(tool='move', at=[0, 0, 0], r=.05, amount=[20, 0, 0])], 128)); y, x = np.nonzero(r[..., 0] > 160); self.assertLess(abs(x.mean() - 63.5 - 12.8), 1.5); self.assertLess(abs(y.mean() - 63.5), 1); np.testing.assert_array_equal(r[:, :30], own[:, :30]); self.assertIs(retouch.redraw(done, own, retouch.slide(body, [], 128)), done)


def hair_material(path, shader='hair.shpk'):
    """A made-up material with one texture, the relief."""
    names = path.encode() + b'\0' + shader.encode() + b'\0'; return struct.pack('<IHHHHBBBB', 0x1030000, 0, 0, len(names), len(path) + 1, 1, 0, 0, 0) + bytes(4) + names + struct.pack('<4HI', 0, 0, 0, 1, 0) + struct.pack('<IIBBBB', textures.NORMAL, 0, 0, 0, 0, 0)
class SecondColour(unittest.TestCase):
    """The second colour goes where it is asked, on the hair only, and for a race that the mod already has."""
    def test_places(self):
        """Left is on the positive side, inverting swaps the halves, the brush adds and removes, and what was not rubbed keeps the picture."""
        P = np.array([[x, y, 0.] for x in (-.05, .05) for y in (0, .01, .02, .28, .29, .3)]); T = np.arange(12).reshape(4, 3); go = lambda mode, swap=False, touched=(): dye.amounts(P, T, np.zeros(12), touched, mode, swap).tolist(); top = dye.STEPS
        self.assertEqual(go('left'), [0, 0, top, top]); self.assertEqual(go('right'), go('left', True)); self.assertEqual(go('tips'), [top, 0, top, 0]); self.assertEqual(go('strands', True), [dye.INVERTED] * 4)
        w = np.repeat([1., 0, 0, 0], 3); self.assertEqual(go('strands', touched=[(w, False)]), [top] + [dye.OWN] * 3); self.assertEqual(go('strands', touched=[(w, False), (w, True)]), [0] + [dye.OWN] * 3)
    def test_material(self):
        for p in ('chara/human/c0201/obj/hair/h0009/texture/c0201h0009_hir_norm.tex', 'Chara/me/n.tex'):
            raw = hair_material(p); l = [dye.material(raw, c) for c in (0, 4, dye.INVERTED)]; self.assertEqual(len({q for *_, q in l}), 3)
            for new, old, q in l: self.assertEqual((len(new), old, len(q)), (len(raw), p.lower(), len(p))); self.assertEqual(textures.material(new)[2][textures.NORMAL], q)
        self.assertTrue(dye.of_hair(raw)); self.assertFalse(dye.of_hair(hair_material('chara/a.tex', 'character.shpk'))); self.assertFalse(dye.of_hair(b''))
    def test_race_of_the_mod(self):
        """Changed where it is, in the pack: the hair takes the colour, the ribbon does not, and each option keeps its own picture."""
        P, T, w = band((.06, 1.5, 0), .004, .1, 0, (1.,), 11); l = [piece(P, T, ['j_kao'], w), piece(P + (0, 0, .05), T, ['j_kao'], w)]; l[0].mat, l[1].mat = '/mt_c0201h0009_hir_b.mtrl', '/mt_c0201h0009_acc_b.mtrl'; at = 'chara/human/c0201/obj/hair/h0009/'; norm = 'chara/made/up_norm.tex'; grey = [tex.tex(np.full((16, 16, 4), v, 'u1')) for v in (60, 90)]
        f = pack('ribbon.pmp', 4, {at + 'model/c0201h0009_hir.mdl': ('a/hair.mdl', mdl.write(l)), at + 'material/v0001/mt_c0201h0009_hir_b.mtrl': ('a/b.mtrl', hair_material(norm)), at + 'material/v0001/mt_c0201h0009_acc_b.mtrl': ('a/acc.mtrl', hair_material('chara/made/acc.tex', 'character.shpk')), norm: ('a/n.tex', grey[0])}); m = mod.Mod(f); m.groups[0]['Options'][1]['Files'][norm] = m.put(grey[1], 'n2.tex')
        with patch.object(mod.sqpack, 'read', lambda p: None): mod.adjust_race(m, 9, '0201', colour=('left', False))
        made = mdl.read(m.first(at + 'model/c0201h0009_hir.mdl'))[0]; self.assertEqual({x.mat for x in made}, {'/mt_c0201h0009_hir_b_dye4.mtrl', '/mt_c0201h0009_acc_b.mtrl'}); self.assertEqual(sum(len(x.tris) for x in made), 2 * len(T)); q = textures.material(m.first(at + 'material/v0001/mt_c0201h0009_hir_b_dye4.mtrl'))[2][textures.NORMAL]; seen = [np.asarray(textures.decode(m.read(n)))[0, 0].tolist() for _, _, k, n in m.files() if k == q]; self.assertEqual(len(seen), 2)
        for a, v in zip(seen, (60, 90)): np.testing.assert_allclose(a, (v, v, 255, v), atol=2)
    def test_only_what_changes(self):
        """A race of the mod that is checked and left as it is does not make a pack."""
        p = project.Project.__new__(project.Project); i = project.Item('hair', 'hair:9', ['0201'], [('', [('', '0201')]), ('', [('', '1201')])], 9); p.items = [i]; go = lambda **k: (setattr(p, 'edits', [dict(plan={'hair:9': k})]), setattr(p, 'pos', 1), bool(p.changes()))[-1]
        self.assertFalse(go(to=['0201'])); self.assertTrue(go(to=['1201'])); self.assertTrue(go(to=['0201'], colour='left')); self.assertTrue(go(to=['0201'], edits={'0201': [dict(tool='dye')]})); self.assertFalse(go(to=[], colour='left')); self.assertEqual(p.source(i, '0201'), '0201')
    def test_eraser(self):
        """It takes the colour off the triangle under it, however large, and nothing further; the older corrections give what they gave."""
        P = np.array([[0, 1, 0], [.1, 1, 0], [0, 1.1, 0], [.1, 1.1, 0], [.3, 1, 0], [.4, 1, 0], [.3, 1.1, 0]], float); T = np.array([[0, 1, 2], [1, 3, 2], [4, 5, 6]]); H = retouch.Hair([(P, T)], '0201'); top = dye.STEPS
        def go(l, *mode): Q, kept = H.replay(json.loads(json.dumps(l))); self.assertTrue(kept.all()); np.testing.assert_array_equal(Q, P); return H.dyed(H.touched, *mode)[0].tolist()
        rub = dict(tool='undye', path=[[.03, 1.03, 0]], r=.005, amount=100.); full = dict(tool='dye', path=[[.05, 1.05, 0]], r=1, amount=100.)
        self.assertEqual(go([rub], 'none', True), [0, top, top]); self.assertEqual(go([{**rub, 'mirror': True}], 'none', True), [0, top, top]); self.assertEqual(go([rub]), [0, dye.OWN, dye.OWN]); self.assertEqual(go([full, rub]), [0, top, top]); self.assertEqual(go([rub, full]), [top] * 3)
        self.assertEqual(go([{**rub, 'tool': 'dye', 'off': True}], 'none', True), [top] * 3); self.assertEqual(go([{**rub, 'path': [[.03, 1.03, .02]]}], 'none', True), [top] * 3); self.assertFalse(dye.plain('strands', False, [rub]))
    def test_bucket(self):
        """Sewn in one piece, the strands are parted by the seams of the picture; a double layer goes with its strand; the other side only when it is asked for."""
        P = np.array([[x + d, y, 0] for x in (.02, -.08) for d in (0, .02, .02, .04) for y in (1, 1.1)], float); one = np.array([[0, 1, 2], [1, 3, 2], [4, 5, 6], [5, 7, 6]]); T = np.concatenate([one, one + 8, one[:2, ::-1]]); UV = np.zeros((16, 2)); UV[:, 0] = np.repeat([.1, .2, .5, .6] * 2, 2); UV[:, 1] = np.tile([0, .5], 8)
        P2, UV2 = np.r_[P, P[:4]], np.r_[UV, UV[:4] + .3]; T[8:] = one[:2, ::-1] + 16; H = retouch.Hair([(P2, T)], '0201', None, [UV2]); self.assertEqual(len(np.unique(H.strands())), 4); top = dye.STEPS
        def go(l, *mode): H.replay(json.loads(json.dumps(l))); return H.dyed(H.touched, *mode)[0].tolist()
        a = dict(tool='fill', at=[.03, 1.05, 0], amount=100.); self.assertEqual(go([a], 'none'), [top] * 2 + [0] * 6 + [top] * 2); self.assertEqual(go([{**a, 'off': True}], 'none', True), [0] * 2 + [top] * 6 + [0] * 2); self.assertEqual(go([a]), [top] * 2 + [dye.OWN] * 6 + [top] * 2)
        self.assertEqual(go([{**a, 'mirror': True}], 'none'), [top] * 2 + [0] * 4 + [top] * 4); self.assertEqual(go([{**a, 'at': [.5, 1, 0]}], 'none'), [0] * 10); self.assertEqual(go([a, {**a, 'off': True}], 'none'), [0] * 10); self.assertFalse(dye.plain('strands', False, [a]))
    def test_brushes_follow_the_mouse(self):
        from styleweave import own; self.assertEqual(set(own.BRUSHES), set(retouch.RUBBED))


if __name__ == '__main__': unittest.main()
