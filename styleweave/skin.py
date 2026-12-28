"""Tattoos, scars and other pictures drawn on the skin of the body, given to another body, race or gender.

Each family of bodies has its own plan of the skin. A body is moved onto the other with the bones of the game, then closed in on its surface: every place of the new texture then knows which place of the first one shows the same skin."""
import hashlib, re
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from . import geo, lamp, makeup, mdl, races, sqpack, textures
from .language import txt
B = 'chara/human/c{0}/obj/body/b{1}/texture/'
def _set(path, names): return {kind: path + n for kind, n in zip(('base', 'norm', 'mask'), names)}
def _game(r, b='0001'): return _set(B.format(r, b), (f'c{r}b{b}_base.tex', f'c{r}b{b}_norm.tex', f'c{r}b{b}_mask.tex'))
def _old(r, b='0001'): return _set(B.format(r, b), (f'c{r}b{b}_b_d.tex', f'c{r}b{b}_b_n.tex', f'c{r}b{b}_b_s.tex'))
def _bibo(n): return _set('chara/', (f'bibo_{n}_base.tex', f'bibo_{n}_norm.tex', f'bibo_{n}_mask.tex'))
def _gen3(r, n, b='0001'): return _set(B.format(r, b), (f'tfgen3{n}_base.tex', f'tfgen3{n}_norm.tex', f'tfgen3{n}_mask.tex'))
WOMEN = 'Midlander, Elezen, Miqo’te, Roegadyn', 'Highlander', 'Raen', 'Xaela', 'Hrothgar', 'Viera'; MEN = 'Midlander, Elezen, Miqo’te', 'Highlander', 'Raen', 'Xaela', 'Viera'
BODIES = {       # name: (race of the models, end of the name of the skin material, words of the mods that hold it, {who: textures})
    'Bibo+': ('0201', r'b0001_bibo\.mtrl$', ('bibo+', 'rue+', 'yet another body', 'tre-', 'lavabod', 'citrus', 'muse'), dict(zip(WOMEN, map(_bibo, ('mid', 'high', 'raen', 'xaela', 'hroth', 'viera'))))),
    'Gen3': ('0201', r'c0[12]01b0001_b\.mtrl$', ('pythia', 'tight', 'gen3', 'eve'), dict(zip(WOMEN, (_gen3('0201', 'midf'), _gen3('0401', 'highf'), _gen3('1401', 'raenf'), _gen3('1401', 'xaelaf', '0101'), _gen3('1601', 'hrothf'), _gen3('1801', 'vieraf'))))),
    'TBSE': ('0101', r'c0101b0001_b\.mtrl$', ('the body se-3', 'the body se'), dict(zip(MEN, (_old('0101'), _old('0301'), _old('1301'), _old('1301', '0101'), _old('1701'))))),
    'HR3': ('0901', r'c0901b0001_b\.mtrl$', ('hrbody', 'hr3'), {'Roegadyn': _old('0901'), 'Hrothgar': _old('1501')}),
    'FluxHD (women)': ('1201', r'b0001_fluxhd_female\.mtrl$', ('fluxhd2', 'fluxhd'), {'Lalafell': _set(B.format('1101', '0001'), ('fluxhd_female_base.tex', 'fluxhd_female_norm.tex', 'fluxhd_female_mask.tex'))}),
    'FluxHD (men)': ('1101', r'b0001_fluxhd_male\.mtrl$', ('fluxhd2', 'fluxhd'), {'Lalafell': _set(B.format('1101', '0001'), ('fluxhd_male_base.tex', 'fluxhd_male_norm.tex', 'fluxhd_male_mask.tex'))}),
    'Otopop': ('1201', r'b0001_g\.mtrl$', ('otopop',), {'Lalafell': _set(B.format('1101', '0001'), ('v01_c1101b0001_g_d.tex', 'v01_c1101b0001_g_n.tex', 'v01_c1101b0001_g_s.tex'))}),
    'Game (women)': ('0201', None, (), dict(zip(WOMEN, (_game('0201'), _game('0401'), _game('1401'), _game('1401', '0101'), _game('1601'), _game('1801'))))),
    'Game (men)': ('0101', None, (), dict(zip(MEN, (_game('0101'), _game('0301'), _game('1301'), _game('1301', '0101'), _game('1701'))))),
    'Game (Roegadyn, Hrothgar men)': ('0901', None, (), {'Roegadyn': _game('0901'), 'Hrothgar': _game('1501')}),
    'Game (Lalafell)': ('1101', None, (), {'Lalafell': _game('1101')})}
LABELS = {n: n for n in BODIES} | {'Bibo+': 'Bibo+ (also YAB+, Rue+, Tre+, LavaBod+…)', 'Gen3': 'Gen3 (Pythia, Tight & Firm…)', 'FluxHD (women)': 'FluxHD, women', 'FluxHD (men)': 'FluxHD, men', 'Game (women)': 'Vanilla body, women', 'Game (men)': 'Vanilla body, men', 'Game (Roegadyn, Hrothgar men)': 'Vanilla body, tall men', 'Game (Lalafell)': 'Vanilla body, Lalafell'}
def mirror(name): return BODIES[name][1] is None       # the skin of the game shows the same half on both sides
OTHER = {'tf3gen3hrothf': 'tfgen3hrothf', 'tfgen3viera_': 'tfgen3vieraf_'}       # names used by some mods for the same thing
def plain(path):
    p = path.lower()
    for a, b in OTHER.items(): p = p.replace(a, b)
    m = re.match(r'(chara/human/c\d{4}/obj/body/b\d{4}/texture/c\d{4}b\d{4})_([dns])\.tex$', p); return p if not m else f'{m[1]}_{dict(d="base", n="norm", s="mask")[m[2]]}.tex'
@lru_cache(1)
def _known(): return {p: (b, who, kind) for b, (*_, l) in BODIES.items() for who, f in l.items() for kind, p in f.items()}
def recognise(path):
    """(body, who, kind) of a texture of skin, or None."""
    return _known().get(plain(path))


# ---------- bodies
VERSION = 1       # to raise when the plans change
PLACES = 'top', 'dwn', 'glv', 'sho'
def read_body(name, mods):
    """Skin of a body: points, triangles, places in the texture, weights. mods: folder of Penumbra."""
    from .mod import Mod
    race, skin, words, _ = BODIES[name]; found = {}
    if skin is None:
        for pl in PLACES: found[pl] = [m for m in mdl.read(sqpack.read(f'chara/equipment/e0000/model/c{race if name != "Game (Lalafell)" else "1101"}e0000_{pl}.mdl'))[0] if m.vc and re.search(r'b0001_a\.mtrl$', m.mat)]
    else:
        folders = [d for w in words for d in sorted(Path(mods).iterdir(), key=lambda d: (len(d.name), d.name)) if w in d.name.lower() and (d / 'meta.json').is_file()]
        for d in dict.fromkeys(folders):
            try: m = Mod(d)
            except (OSError, ValueError): continue
            here, seen = {}, set()
            for _, _, k, n in m.files():
                q = re.match(r'^chara/equipment/e(?:0000|0279|0246)/model/c(\d{4})e\d{4}_(top|dwn|glv|sho)\.mdl$', k)
                if not q or n in seen or q[2] in found or q[1] != race and (q[1], race) != ('1101', '1201'): continue
                seen.add(n)
                try: l = [x for x in mdl.read(m.read(n))[0] if x.vc and re.search(skin, x.mat)]
                except (ValueError, IndexError, KeyError): continue
                area = sum(np.linalg.norm(np.cross(x.P[x.tris[:, 1]] - x.P[x.tris[:, 0]], x.P[x.tris[:, 2]] - x.P[x.tris[:, 0]]), axis=1).sum() for x in l)
                low, high = (min(x.P[:, 1].min() for x in l), max(x.P[:, 1].max() for x in l)) if l else (0, 1)
                if sum(x.vc for x in l) > 700 and not (q[2] == 'dwn' and low > .4 * high): here.setdefault(q[2], []).append((area, sum(x.vc for x in l), l))       # some packs hide another part of the body in this place
            for k, c in here.items(): most = max(x[0] for x in c); found[k] = min((x for x in c if x[0] > .9 * most), key=lambda x: x[1])[2]       # the simplest of those that show the whole skin
            if len(found) == 4: break
    if 'top' not in found or 'dwn' not in found: raise ValueError(txt('The body {body} is not in your Penumbra folder.', body=name))
    ms = [m for pl in PLACES for m in found.get(pl, [])]; bones = sorted({o for m in ms for o in m.bones}); at = np.cumsum([0] + [m.vc for m in ms])
    return dict(P=np.concatenate([m.P for m in ms]), T=np.concatenate([m.tris + k for m, k in zip(ms, at)]), UV=np.mod(np.concatenate([m.UV for m in ms]), 1), W=np.concatenate([m.weights(bones) for m in ms]), bones=bones, race=race)


def limbs(W, bones):
    """0 torso and head, 1 left arm, 2 right arm, 3 left leg, 4 right leg: share of each point."""
    arm, leg = ('ude', 'te_', 'hito', 'naka', 'kusu', 'oya', 'ko_', 'hte', 'nhiji', 'hiji', 'kata', 'iv_nitoukin'), ('asi', 'iv_shiri_x'); r = np.zeros((len(W), 5))
    for i, o in enumerate(bones): k = (1 if any(a in o for a in arm) else 3 if any(a in o for a in leg) else 0); r[:, k + (k > 0 and o.endswith('_r'))] += W[:, i]
    return r / np.maximum(r.sum(1, keepdims=True), 1e-9)


@lru_cache(None)
def skeleton(race):
    """Bones of a race at rest: ({name: place}, {name: parent})."""
    import struct
    from . import hktag
    b = sqpack.read(f'chara/human/c{race}/skeleton/base/b0001/skl_c{race}b0001.sklb'); s = hktag.parse(b[struct.unpack_from('<I', b, 12)[0] if b[4:8] != b'0021' else struct.unpack_from('<H', b, 10)[0]:]).find('hkaSkeleton')[0]; names = [o['name'] for o in s['bones']]; up = list(s['parentIndices']); M = []
    for i, r in enumerate(s['referencePose']): x, y, z, w = r[4:8]; m = np.eye(4); m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(r[8:11]); m[:3, 3] = r[:3]; M.append(M[up[i]] @ m if up[i] >= 0 else m)
    return {n: m[:3, 3] for n, m in zip(names, M)}, {n: names[p] if p >= 0 else None for n, p in zip(names, up)}


NEXT = dict(j_kosi='j_sebo_a', j_sebo_a='j_sebo_b', j_sebo_b='j_sebo_c', j_sebo_c='j_kubi', j_kubi='j_kao')
for _s in 'lr':
    NEXT |= {f'j_sako_{_s}': f'j_ude_a_{_s}', f'j_ude_a_{_s}': f'j_ude_b_{_s}', f'j_ude_b_{_s}': f'j_te_{_s}', f'n_hkata_{_s}': f'j_ude_b_{_s}', f'n_hhiji_{_s}': f'j_te_{_s}', f'n_hte_{_s}': f'j_te_{_s}', f'j_te_{_s}': f'j_naka_a_{_s}', f'j_asi_a_{_s}': f'j_asi_c_{_s}', f'j_asi_b_{_s}': f'j_asi_c_{_s}', f'j_asi_c_{_s}': f'j_asi_d_{_s}', f'j_asi_d_{_s}': f'j_asi_e_{_s}'} | {f'j_{d}_a_{_s}': f'j_{d}_b_{_s}' for d in ('hito', 'naka', 'kusu', 'oya', 'ko')}
START = {f'n_hkata_{s}': f'j_ude_a_{s}' for s in 'lr'} | {f'n_hhiji_{s}': f'j_ude_b_{s}' for s in 'lr'} | {f'n_hte_{s}': f'j_ude_b_{s}' for s in 'lr'} | {f'j_asi_b_{s}': f'j_asi_a_{s}' for s in 'lr'}
def _segment(o, J, up):
    a = START.get(o, o); n = NEXT.get(a) or NEXT.get(o)
    if n in J: return J[a], J[n]
    p = up.get(a); q = J[p] if p in J else J[a] - [0, .05, 0]; return J[a], 2 * J[a] - q       # last bone of a chain: as long as the one before


def bones_moved(a, b):
    """Matrix of each bone that carries body a, to the race of body b: every limb is turned, lengthened and thickened as the skeleton and the body of the other ask."""
    (Ja, ua), (Jb, ub) = skeleton(a['race']), skeleton(b['race']); W = a['W']; known = [i for i, o in enumerate(a['bones']) if o in Ja and o in Jb]; near = W.T @ W; M = np.empty((len(a['bones']), 4, 4))
    def thick(x, J, up):
        r = {}
        for i, o in enumerate(x['bones']):
            if o not in J: continue
            m = x['W'][:, i] > .5
            if m.sum() < 6: continue
            p, q = _segment(o, J, up); d = geo.unit((q - p)[None])[0]; v = x['P'][m] - p; r[o] = np.median(np.linalg.norm(v - (v @ d)[:, None] * d, axis=1))
        return r
    ta, tb = thick(a, Ja, ua), thick(b, Jb, ub); every = np.median([tb[o] / ta[o] for o in ta if o in tb])
    for i, o in enumerate(a['bones']):
        if i not in known: o = a['bones'][known[int(np.argmax(near[i, known]))]]
        (p, q), (s, t) = _segment(o, Ja, ua), _segment(o, Jb, ub); u, v = q - p, t - s; lu, lv = np.linalg.norm(u), np.linalg.norm(v); u, v = u / max(lu, 1e-9), v / max(lv, 1e-9); c = np.cross(u, v); K = np.array([[0, -c[2], c[1]], [c[2], 0, -c[0]], [-c[1], c[0], 0]]); R = np.eye(3) + K + K @ K / (1 + u @ v); g = tb[o] / ta[o] if o in ta and o in tb else every; g = np.clip(g, every * .6, every * 1.6); l = np.clip(lv / max(lu, 1e-9), every * .4, every * 2.5); A = R @ (g * np.eye(3) + (l - g) * np.outer(u, u)); M[i] = np.eye(4); M[i, :3, :3] = A; M[i, :3, 3] = s - A @ p
    return M


def _trunk(b, J):
    """The trunk by levels, from the crotch to the neck: heights, half width, middle and half depth."""
    m = limbs(b['W'], b['bones'])[:, 0] > .6; P = b['P'][m]; mid = np.abs(P[:, 0]) < .12 * np.ptp(P[:, 0]); y = [P[mid, 1].min(), *(J[o][1] for o in ('j_sebo_a', 'j_sebo_b', 'j_sebo_c', 'j_kubi')), P[:, 1].max()]; y = np.interp(np.linspace(0, 5, 21), range(6), np.maximum.accumulate(np.array(y) + np.arange(6) * 1e-6)); h = np.gradient(y); r = []
    for v, e in zip(y, h):
        q = P[np.abs(P[:, 1] - v) < max(e, 1e-4)]; q = q if len(q) > 8 else P[np.argsort(np.abs(P[:, 1] - v))[:12]]; z = np.percentile(q[:, 2], (3, 97)); r.append((np.percentile(np.abs(q[:, 0]), 95), z.mean(), max(np.ptp(z) / 2, 1e-3)))
    k = np.array(r); k = np.apply_along_axis(lambda c: np.convolve(np.pad(c, 1, 'edge'), (.25, .5, .25), 'valid'), 0, k); return y, k


def _posed(a, b):
    """Body a brought to the shape of body b: the limbs by their bones, the trunk level by level."""
    W = a['W'] / np.maximum(a['W'].sum(1, keepdims=True), 1e-9); M = bones_moved(a, b); X = np.einsum('vb,bij,vj->vi', W, M[:, :3, :3], a['P']) + W @ M[:, :3, 3]; (ya, ka), (yb, kb) = _trunk(a, skeleton(a['race'])[0]), _trunk(b, skeleton(b['race'])[0]); P = a['P']; g = limbs(a['W'], a['bones']); t = np.interp(P[:, 1], ya, np.arange(len(ya))); at = lambda k, c: np.interp(t, np.arange(len(ya)), k[:, c]); over = P[:, 1] - np.clip(P[:, 1], ya[0], ya[-1])
    Y = np.stack([P[:, 0] * at(kb, 0) / at(ka, 0), np.interp(t, np.arange(len(yb)), yb) + over * np.ptp(yb) / np.ptp(ya), at(kb, 1) + (P[:, 2] - at(ka, 1)) * at(kb, 2) / at(ka, 2)], 1)
    own = np.array([o.startswith(('j_kosi', 'j_sebo', 'j_kubi', 'j_kao')) or not o.startswith(('j_', 'n_')) for o in a['bones']]) * 1.; s = (W @ own) * g[:, 0]; s = s[:, None]; return X * (1 - s) + Y * s


def bring(a, b, rounds=6):
    """Points of body a laid on body b."""
    X = a['P'] if a['race'] == b['race'] else _posed(a, b); F = geo.Fabric(a['P'], a['T']); Ga, Gb = limbs(a['W'], a['bones']), limbs(b['W'], b['bones']); S = geo.Surface(b['P'], b['T'], Gb, .06); w = geo.weld_vertices(a['P'])
    for i in range(rounds):
        N = geo.normals_of(X, a['T'], w); e, d, j = S.signed_distance(X, lambda q, k: ((Ga[q] * S.G[k]).sum(1) > .15) & ((N[q] * S.N[k]).sum(1) > .3)); ok = j >= 0; D = np.where(ok[:, None], S.P[np.maximum(j, 0)] - X, 0); m, c = F.average(D), F.average(ok.astype(float)); m = m / np.maximum(c, .2)[:, None]
        X = X + F.smooth_out(m, (60, 40, 20, 10, 5, 2)[min(i, 5)])[F.w]
    return X


def mirrored(b):
    """True when both sides of the body show the same half of the texture."""
    T = b['T']; c, u = b['P'][T].mean(1)[:, 0], (b['UV'][T].mean(1) * 128).astype(int); k = u[:, 1] * 128 + u[:, 0]; l, r = np.unique(k[c > .01]), np.unique(k[c < -.01]); return len(np.intersect1d(l, r)) > .5 * min(len(l), len(r))


def raster(b, n, side=1):
    """For each place of the texture: point, normal, limbs; and which places are covered. side: the one kept (1 left, -1 right) if the texture serves both."""
    P, T, U = b['P'], b['T'], b['UV']
    if mirrored(b): T = T[P[T].mean(1)[:, 0] * side > -.002]
    b = dict(b, T=T); N = geo.normals_of(P, T, geo.weld_vertices(P)); V = np.hstack([P, N, limbs(b['W'], b['bones'])]); t = T[(np.ptp(U[T], axis=1) < .5).all(1)]; q = U[t]; size = np.clip(np.ceil(np.linalg.norm(q - np.roll(q, 1, 1), axis=2).max(1) * n * 1.7).astype(int), 1, 400); r = np.zeros((n * n, V.shape[1]), 'f4'); has = np.zeros(n * n, bool)
    for k in np.unique(size):
        C = np.array([(x, y, k - x - y) for x in range(k + 1) for y in range(k + 1 - x)]) / k
        for s in np.array_split(t[size == k], (size == k).sum() * len(C) // 1000000 + 1): uv = np.einsum('sk,nkc->nsc', C, U[s]).reshape(-1, 2); i = np.clip((uv * n).astype(int), 0, n - 1); i = i[:, 1] * n + i[:, 0]; r[i] = np.einsum('sk,nkc->nsc', C, V[s]).reshape(-1, V.shape[1]); has[i] = True
    return r, has


def spread(at, has, steps=10):
    """The map continued a little outside the pieces of the texture, so that no edge shows."""
    n = at.shape[0]
    for _ in range(steps):
        s, c = np.zeros((n, n, 2)), np.zeros((n, n), int)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)): h = np.roll(has, (dy, dx), (0, 1)) & ~has & (c == 0); s[h] = np.roll(at, (dy, dx), (0, 1))[h]; c[h] = 1
        at = np.where((c > 0)[..., None], s, at); has = has | (c > 0)
    return at, has


def where(a, b, n=1024, side=1):
    """Map (n x n x 2): place of the texture of body a for each place of the texture of body b, -9 where there is none; and the share kept (0..1)."""
    X = bring(a, b); T = a['T'][(np.ptp(a['UV'][a['T']], axis=1) < .5).all(1)]; S = geo.Surface(X, T, limbs(a['W'], a['bones']), .03); owner = np.tile(np.arange(len(T)), 7); w = geo.weld_vertices(X)
    # triangle of each point of the surface: its corners are kept in S.I
    r, has = raster(b, n, side); q = r[has]; Q, N, G = q[:, :3], geo.unit(q[:, 3:6]), q[:, 6:]; e, d, j = S.signed_distance(Q, lambda i, k: ((G[i] * S.G[k]).sum(1) > .1) & ((N[i] * S.N[k]).sum(1) > .2)); ok = j >= 0; j = np.maximum(j, 0)
    t = S.I[j]; A, u, v = X[t[:, 0]], X[t[:, 1]] - X[t[:, 0]], X[t[:, 2]] - X[t[:, 0]]; x = Q - A; uu, vv, uv, xu, xv = (u * u).sum(1), (v * v).sum(1), (u * v).sum(1), (x * u).sum(1), (x * v).sum(1); D = np.maximum(uu * vv - uv * uv, 1e-18); s, z = np.clip((vv * xu - uv * xv) / D, -.7, 1.7), np.clip((uu * xv - uv * xu) / D, -.7, 1.7)
    U = a['UV'][t]; p = U[:, 0] + (U[:, 1] - U[:, 0]) * s[:, None] + (U[:, 2] - U[:, 0]) * z[:, None]; at = np.full((n * n, 2), -9.); at[has] = np.where(ok[:, None], p, -9); keep = np.zeros(n * n, 'f4'); keep[has] = ok & (d < .025); at, _ = spread(at.reshape(n, n, 2), (at[:, 0] > -5).reshape(n, n)); keep = np.asarray(Image.fromarray((keep.reshape(n, n) * 255).astype('u1')).filter(ImageFilter.MaxFilter(17)), 'f4') / 255
    return at.astype('f4'), keep


def without(new, skins):
    """Among the known skins (RGBA arrays), the one on which this texture was drawn, and how far it is (0..255)."""
    small = lambda a: makeup.size(a[..., :3], 256, 256).astype(float); N = small(new); l = [np.median(np.abs(N - small(s)).max(2)) for s in skins]; i = int(np.argmin(l)); return skins[i], float(l[i])


def _packs(name, mods):
    """(name of the pack, its files) for every pack that really is this body, not only a picture for it."""
    from .mod import Mod
    words = BODIES[name][2]
    for d in dict.fromkeys(d for w in words for d in sorted(Path(mods).iterdir(), key=lambda d: (len(d.name), d.name)) if w in d.name.lower() and (d / 'meta.json').is_file()):
        try: m = Mod(d)
        except (OSError, ValueError): continue
        l = list(m.files())
        if any(re.match(r'chara/equipment/e(0000|0279|0246)/model/.*_top\.mdl$', k) for _, _, k, _ in l): yield d.name, m, l
def held(name, mods):
    """Skins that these packs contain. None: the game has them all."""
    return None if mirror(name) else {plain(k) for _, _, l in _packs(name, mods) for _, _, k, _ in l if '/body/' in k or k.startswith('chara/bibo')}
def skins(name, who, kind, mods, most=6):
    """Bare skins that exist for a body: [(name of the pack, option, RGBA)]. The game's own for its bodies."""
    r = []; path = BODIES[name][3][who][kind]
    if mirror(name): raw = sqpack.read(path); return [('Final Fantasy XIV', '', np.asarray(textures.decode(raw)))] if raw else []
    wanted = plain(path); seen = set()
    for title, m, l in _packs(name, mods):
        for g, o, k, n in l:
            if plain(k) != wanted or n in seen: continue
            seen.add(n)
            try: r.append((title, o.get('Name', ''), np.asarray(textures.decode(m.read(n)))))
            except (OSError, ValueError, KeyError): continue
            if len(r) >= most: return r
    return r


# ---------- figure of the previews
FIGURE = lambda r: '1101' if r in ('1101', '1201') else '0901' if r in ('0901', '1501') else '0201' if races.woman(r) else '0101'
@lru_cache(None)
def figure(race):
    """Body of the game in its underwear, for the previews: ([skin], [clothes])."""
    ms = []
    for pl in PLACES:
        path = lambda r: f'chara/equipment/e0000/model/c{r}e0000_{pl}.mdl'; b = race if races.exists(path(race)) else FIGURE(race)
        for m in mdl.read(sqpack.read(path(b)))[0]:
            if not m.vc: continue
            if b != race: m.set(0, races.move(m.P, m.weights(), m.bones, b, race, 'j_kosi')[0])
            ms.append(m)
    is_skin = lambda m: bool(re.search(r'b0001_a\.mtrl$', m.mat)); return [m for m in ms if is_skin(m)], [m for m in ms if not is_skin(m)]
def mannequin(race):
    """Its skin as a body, each side with its own half of the texture."""
    ms = figure(race)[0]; bones = sorted({o for m in ms for o in m.bones}); at = np.cumsum([0] + [m.vc for m in ms]); P = np.concatenate([m.P for m in ms]); T = np.concatenate([m.tris + k for m, k in zip(ms, at)]); U = np.mod(np.concatenate([m.UV for m in ms]), 1); W = np.concatenate([m.weights(bones) for m in ms]); n = len(P); side = P[T].mean(1)[:, 0] < 0
    return dict(P=np.concatenate([P, P]), T=T + n * side[:, None], UV=np.concatenate([U * [.5, 1], U * [.5, 1] + [.5, 0]]), W=np.concatenate([W, W]), bones=bones, race=race)


UP = -1       # measured on the reliefs of the game and of the bodies: green goes up
def turns(at, up=UP):
    """How a direction of the relief changes with the plan: the closest rotation (or mirror) at each place, (n x n x 4). up: 1 if green goes down the picture, -1 if it goes up."""
    j = lambda axis: np.stack([np.roll(at, -1, axis) - at, at - np.roll(at, 1, axis)]); pick = lambda d: np.where((np.abs(d[0]).max(-1) < np.abs(d[1]).max(-1))[..., None], d[0], d[1]); J = np.stack([pick(j(1)), pick(j(0))], -1).astype(float); J[np.abs(J).max((-1, -2)) > .02] = 0; J += 1e-7 * np.eye(2)       # columns: a step to the right and a step down, seen in the first texture
    for x in (0, 1): J = sum(np.roll(J, k, x) for k in range(-2, 3)) / 5       # a direction does not change from one pixel to the next
    d = np.sign(np.linalg.det(J)); d[d == 0] = 1
    c, s = J[..., 0, 0] + d * J[..., 1, 1], J[..., 1, 0] - d * J[..., 0, 1]; l = np.maximum(np.hypot(c, s), 1e-12); c, s = c / l, s / l       # J is close to [[c, -d s], [s, d c]]; its transpose brings a direction back
    return np.stack([c, up * s, -up * d * s, d * c], -1).astype('f4')


def base_of(new, skins, kind, zone=None):
    """The bare skin below a texture, and where something may be drawn (None: anywhere, the skin is known). zone: where the other textures of the same tattoo are drawn."""
    old, far = without(new, skins)
    if far <= makeup.KNOWN: return old, None
    return makeup.settle(new, old, zone if kind != 'base' else None), np.ones((8, 8), 'f4') if zone is None or kind == 'base' else zone
def zone_of(pairs):
    """Where a tattoo is drawn, from [(texture, its bare skins, kind)]; None when nothing says it."""
    z = [makeup.drawn(new, base_of(new, skins, kind)[0]) for new, skins, kind in pairs if skins]; z = np.max(z, 0) if z else None; return None if z is None or z.mean() < .001 else z


@lru_cache(None)
def material(name, who, mods):
    """(path in the game, content) of the material of a bare skin, or None."""
    wanted = {plain(p) for k, p in BODIES[name][3][who].items() if k != 'mask'}
    def fits(raw):
        try: return lamp.is_skin(raw) and bool(wanted & {plain(p) for p in textures.material(raw)[2].values()})
        except (ValueError, IndexError, KeyError): return False
    if mirror(name):
        m = re.match(r'(chara/human/c(\d{4})/obj/body/b(\d{4})/)', BODIES[name][3][who]['base']); p = f'{m[1]}material/v0001/mt_c{m[2]}b{m[3]}_a.mtrl'; raw = sqpack.read(p); return (p, raw) if raw and fits(raw) else None
    for _, m, l in _packs(name, mods):
        for _, _, k, n in l:
            if '/obj/body/' in k and k.endswith('.mtrl') and fits(raw := m.read(n)): return k, raw


def convert(new, old, own, plan, kind='base', whole=False, strength=1., only=None, shines=False):
    """new: texture of the mod, old: the bare skin it was drawn on, own: skin of the new body, plan: where(). RGBA arrays. only: see base_of(). shines: the material makes a light where the relief is opaque."""
    at, keep = plan
    if kind == 'norm' and shines: old, own = old.copy(), own.copy(); old[..., 3] = own[..., 3] = 0       # no light but the one of the drawing: the bare skins are opaque everywhere
    r = makeup.carry(new, old, own, at, keep, whole, strength, turns(at) if kind == 'norm' else None, only)
    if kind == 'norm' and not shines: r[..., 3] = np.clip(makeup.size(own, r.shape[1], r.shape[0])[..., 3], 0, 255)
    return r


# Race whose dummy stands for a skin.
_WHO = {('w', WOMEN[0]): '0201', ('w', 'Highlander'): '0401', ('w', 'Raen'): '1401', ('w', 'Xaela'): '1401', ('w', 'Hrothgar'): '1601', ('w', 'Viera'): '1801', ('m', MEN[0]): '0101', ('m', 'Highlander'): '0301', ('m', 'Raen'): '1301', ('m', 'Xaela'): '1301', ('m', 'Viera'): '1701', ('m', 'Roegadyn'): '0901', ('m', 'Hrothgar'): '1501'}
DUMMIES = {(n, w): r if 'Lalafell' in l else _WHO['w' if races.woman(r) else 'm', w] for n, (r, _, _, l) in BODIES.items() for w in l}
def dummy_of(name, who): return DUMMIES[name, who]
