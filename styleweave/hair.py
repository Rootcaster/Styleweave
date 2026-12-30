"""A hairstyle of a mod, given to a race for which it was not made."""
import re
from functools import lru_cache
import numpy as np
from . import dye, geo, mdl, races, sqpack, swing, textures
from .language import txt
KEY = re.compile(r'^chara/human/c(\d{4})/obj/hair/h(\d{4})/model/c\1h\2_hir\.mdl$')
EARS = 'ears'       # materials added for the ears of the game
MATERIAL = re.compile(r'^/mt_c(\d{4})h(\d{4})_(.+)\.mtrl$')
VIERA = '1701', '1801'       # their ears are models apart
CATS = '0701', '0801'       # the ears of the Miqo'te are part of their hairstyles
TUFT = .04
GAP = .0025       # at least this far from the skin, when the original was
def key(r, h): return f'chara/human/c{r}/obj/hair/h{h:04}/model/c{r}h{h:04}_hir.mdl'


@lru_cache(None)
def _head(r, f):
    skin, _ = races.face(r, f); P = np.concatenate([m.P for m in skin]); n = np.cumsum([0] + [m.vc for m in skin]); T = np.concatenate([m.tris + k for m, k in zip(skin, n)]); return geo.Surface(P, T, h=.05)
def _above(P, r, f): e, d, i = _head(r, f).signed_distance(P); return e, d, i
def _faces(r): l = [f for f in races.face_numbers(r) if f < 200]; return l[:4] or races.face_numbers(r)[:1]


def lift(P, Q, a, b):
    """Raise the hair that would sink into a skull of the new race, and only what the original kept outside."""
    fa = _faces(a)[0]; e0, d0, _ = _above(P, a, fa); up = np.zeros(len(Q)); way = np.zeros((len(Q), 3))
    for f in _faces(b):
        e, d, i = _above(Q, b, f); near = np.isfinite(e) & (d < .05) & (e0 > -.0005) & (d0 < .05); need = np.where(near, np.clip(np.minimum(e0, GAP) - e, 0, .045), 0); m = need > up; up[m] = need[m]; way[m] = _head(b, f).N[np.maximum(i, 0)][m]
    return up, way


def usual_length(a, b): small = lambda r: r in ('1101', '1201'); return 1. if small(a) == small(b) else .84 if small(b) else 1 / .84       # what authors do, measured on hairstyles made for both


def shorten(Q, b, length):
    """Below the chin, the hair is brought closer to the head. The passage is gradual."""
    neck = np.concatenate([m.P for m in races.face(b, _faces(b)[0])[0]])[:, 1].min(); d = np.maximum(neck + .03 - Q[:, 1], 0); t = np.minimum(d / .06, 1); f = 1 + (length - 1) * t; r = Q.copy(); r[:, 1] = Q[:, 1] + d - d * f; return r


# ---------- ears of the Miqo'te
def _pieces(m):
    """(piece of each triangle, weight of each piece on the bones of the ears, weight of each point)"""
    o = [i for i, x in enumerate(m.bones) if x.startswith('j_mimi')]
    part = np.zeros(len(m.tris), int)
    for i, (at, n, _) in enumerate(m.subs): part[at:at + n] = i + 1       # the hairstyles of the game touch the ears, in another part of the model
    t = geo.weld_vertices(np.c_[m.P[m.tris.ravel()], np.repeat(part, 3)]).reshape(-1, 3); p = geo.pieces(int(t.max()) + 1, np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])[t[:, 0]]
    w = m.weights()[:, o].sum(1); return p, np.bincount(p, w[m.tris].mean(1)) / np.maximum(np.bincount(p), 1), w
def ears(m):
    """Triangles of the ears, with what hangs from them. An ear is a piece on its own, held by its bone; a strand beside it follows it only a little."""
    if not len(m.tris) or not any(x.startswith('j_mimi') for x in m.bones): return np.zeros(len(m.tris), bool)
    p, w, _ = _pieces(m); return (w > .4)[p]
def _tufts(m, E):
    """Triangles of the short tufts planted around the ears E, which would leave an empty ring. The real strands are longer."""
    if not len(m.tris) or not any(x.startswith('j_mimi') for x in m.bones): return np.zeros(len(m.tris), bool)
    p, _, w = _pieces(m); n = p.max() + 1; c = m.tris.ravel(); q = np.repeat(p, 3); most, low, high = np.zeros(n), np.full((n, 3), 9.), np.full((n, 3), -9.); np.maximum.at(most, q, w[c]); np.minimum.at(low, q, m.P[c]); np.maximum.at(high, q, m.P[c]); small = np.linalg.norm(high - low, axis=1) < TUFT
    near = np.zeros(m.vc, bool); v = np.unique(c[small[q]]); near[v] = [((E - x) ** 2).sum(1).min() < .02 ** 2 for x in m.P[v]]; all_near = np.ones(n, bool); np.logical_and.at(all_near, q, near[c]); return (small & (most > .05) & all_near)[p]
def _only(m, keep):
    """The mesh with these triangles only."""
    m = m.copy(); new = np.cumsum(keep) - 1; keys = [(n, new[c[k] // 3] * 3 + c[k] % 3, v[k]) for n, c, v in m.keys if (k := keep[c // 3]).any()]; m.keep_tris(keep); m.keys = keys; m.subs = [s for s in m.subs if s[1]]; return mdl.compact(m)
def _sleeves(m, E):
    """Triangles of the bands of hair wrapped around the ears E: a piece on its own, open at both ends, close to the ear all around."""
    r = np.zeros(len(m.tris), bool)
    if not len(m.tris): return r
    w = geo.weld_vertices(m.P); t = w[m.tris]; n = int(w.max()) + 1; e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); p = geo.pieces(n, e[:, 0], e[:, 1]); P = np.zeros((n, 3)); P[w] = m.P; used = np.unique(t)
    low, high = np.full((p.max() + 1, 3), 9.), np.full((p.max() + 1, 3), -9.); np.minimum.at(low, p[used], P[used]); np.maximum.at(high, p[used], P[used]); size = np.linalg.norm(high - low, axis=1); beside = ((low < E.max(0)) & (high > E.min(0))).all(1)
    for i in np.nonzero((size > .03) & (size < .15) & beside)[0]:
        v = used[p[used] == i]
        if max(((E - x) ** 2).sum(1).min() for x in P[v]) > .04 ** 2: continue
        f = p[t[:, 0]] == i; a = np.sort(np.concatenate([t[f][:, [0, 1]], t[f][:, [1, 2]], t[f][:, [2, 0]]]), 1); a, c = np.unique(a[a[:, 0] != a[:, 1]], axis=0, return_counts=True); a = a[c == 1]       # its edges
        if not len(a): continue
        q = geo.pieces(n, a[:, 0], a[:, 1])[a[:, 0]]; ends = [np.unique(a[q == k]) for k in np.unique(q)]; ends = [x for x in ends if (np.bincount(a.ravel())[x] == 2).all()]
        if len(ends) == 2 and all(np.linalg.norm(np.ptp(P[x], axis=0)) > .015 and _around(P[x], E) for x in ends): r |= f
    return r
def _around(Q, E):
    """Does this closed edge go around an ear, seen along it?"""
    side = E[(E[:, 0] > 0) == (Q[:, 0].mean() > 0)]
    if not len(side): return False
    C = Q.mean(0); _, _, V = np.linalg.svd(Q - C, full_matrices=False); a = np.sort(np.arctan2(*((Q - C) @ V[:2].T).T)); near = side[np.argsort(((side - C) ** 2).sum(1))[:8]].mean(0) - C; return np.diff(np.r_[a, a[0] + 2 * np.pi]).max() < 1.6 and np.linalg.norm(near) < np.linalg.norm(Q - C, axis=1).max()
def without_ears(meshes):
    r = []; found = [ears(m) if m.vc else None for m in meshes]; E = [m.P[np.unique(m.tris[e])] for m, e in zip(meshes, found) if m.vc and e.any()]
    if not E: return meshes
    E = np.concatenate(E)
    for m, e in zip(meshes, found):
        if m.vc and (e := e | _tufts(m, E) | _sleeves(m, E)).any():
            if e.all(): continue
            m = _only(m, ~e)
        r.append(m)
        o = [x for x in m.bones if x.startswith('j_mimi')]
        if m.vc and o:       # the strands beside them follow the head
            W = m.weights(); l = [x for x in m.bones if x not in o]; names = l if 'j_kao' in l else [*l, 'j_kao']; V = np.zeros((m.vc, len(names))); V[:, :len(l)] = W[:, [m.bones.index(x) for x in l]]; V[:, names.index('j_kao')] += W[:, [m.bones.index(x) for x in o]].sum(1); m.set_weights(names, V)
    return r
@lru_cache(None)
def _game_ears(r, h):
    """(ears of a hairstyle of the game, files of their material), or None."""
    if not races.exists(key(r, h)): return None
    l = [_only(m, e) for m in mdl.read(sqpack.read(key(r, h)))[0] if m.vc and (e := ears(m)).any()]; files = set()
    for m in l:
        k = MATERIAL.match(m.mat)
        if k: m.mat = f'chara/human/c{k[1]}/obj/hair/h{k[2]}/material/v0001{m.mat}'       # a full path: the material of the game itself
        if not (raw := sqpack.read(m.mat)): return None
        files |= {m.mat.lower(), *(x.lower() for x in textures.material(raw)[2].values())}
    return (l, files) if l else None
def boxes(r, h):
    """Boxes of the bones of a hairstyle of the game."""
    return mdl.read(sqpack.read(key(r, h)))[1]['bonebb'] if races.exists(key(r, h)) else {}
def ears_for(r, h, owned):
    """Ears of the game for a Miqo'te. owned: files that the mod replaces; ears that use them would be drawn with its own pictures."""
    return next(([m.copy() for m in e[0]] for n in (h, *range(1, 13)) if (e := _game_ears(r, n)) and not e[1] & set(owned)), [])


def convert(raw, a, b, h, number=None, length=None, no_ears=True, owned=(), ops=(), colour=('strands', False), dyeable=lambda new, old: False, ears=True, skeletons=None):
    """raw: model of race a, hairstyle h. Returns (model for race b, [(material needed, material of the mod it copies)], skeleton needed or None, notes). number: new number of the hairstyle, the same by default. length: 1 is the usual one for this race. no_ears: those of the Miqo'te do not go to the other races. ops: corrections made by hand, see retouch.py. owned: files that the mod replaces. colour: place of the second colour, see dye.py; its materials are added to the list. dyeable: can this material, copied from that one, take it? skeletons: those of the mod, see swing.py; the files to add are in the notes, under “skeleton”."""
    n = number or h; meshes, extra = mdl.read(raw); notes = {}
    if no_ears and a in CATS and b not in CATS: meshes = without_ears(meshes)
    if not [m for m in meshes if m.vc]: raise ValueError(txt('Nothing remains of this hairstyle: keep at least one strand.'))
    wanted = []; P = [m.P for m in meshes]; Q = []; every = sorted({o for m in meshes for o in m.bones if o.startswith('j_ex_')})
    for m in meshes:
        W = m.weights(); q, L = races.move(m.P, W, m.bones, a, b) if m.vc and m.bones else (m.P, np.tile(np.eye(3), (m.vc, 1, 1))); Q.append(q)
        if m.vc:
            N = geo.unit(np.einsum('vij,vj->vi', np.linalg.inv(L).transpose(0, 2, 1), m.N)); m.set(3, N)
            if len(m.base): m.delta = np.einsum('vij,vj->vi', L[m.base], m.delta)
    p, q = np.concatenate(P), np.concatenate(Q); at = np.cumsum([0] + [len(x) for x in Q]); T = np.concatenate([m.tris + k for m, k in zip(meshes, at)])
    size = usual_length(a, b) * (length or 1)
    down = lambda x: shorten(x, b, size) if size != 1 else x; q = down(q)
    up, way = lift(p, q, a, b) if a != b else (np.zeros(len(q)), q); raised = up > 0
    if raised.any():
        F = geo.Fabric(p, T); H = np.zeros(F.n); np.maximum.at(H, F.w, up); D = F.average(way * up[:, None]); D = geo.unit(F.smooth_out(D, 6)) ; H = F.slope(H, F.average(q), .25, 30); q = q + (D * H[:, None])[F.w]
        notes['lifted'] = int(raised.sum()), float(up.max())
    for m, i, j in zip(meshes, at, at[1:]):
        if m.vc: m.set(0, q[i:j])
    seen = set()
    for m in meshes:
        k = MATERIAL.match(m.mat)
        if not k: continue       # a full path: the same for every race
        old = m.mat; new = f'/mt_c{races.owner(b, n)}h{n:04}_{k[3]}.mtrl'; m.mat = new
        if old not in seen: seen.add(old); folder = lambda r, x: f'chara/human/c{r}/obj/hair/h{x:04}/material/v0001'; wanted.append((folder(races.owner(b, n), n) + new, folder(k[1], int(k[2])) + old))
    skeleton = None
    if every:
        known = skeletons or swing.Skeletons(); got = swing.find(known, every, a, b, h, n, down)
        if got: skeleton = None if got[0] == races.hair_skeletons().get((b, n)) == known.number(b, n) else got[0]; notes['skeleton'] = got[1]
        else:       # nothing knows these bones: the hair follows the head, without moving on its own
            notes['still'] = every
            for m in meshes:
                if m.vc and set(m.bones) & set(every):
                    W = m.weights(); keep = [o for o in m.bones if o not in every]; names = keep if 'j_kao' in keep else [*keep, 'j_kao']; V = np.zeros((m.vc, len(names))); V[:, :len(keep)] = W[:, [m.bones.index(o) for o in keep]]; V[:, names.index('j_kao')] += W[:, [m.bones.index(x) for x in m.bones if x in every]].sum(1); m.set_weights(names, V)
    if b in CATS and a not in CATS and ears:       # their material goes into the pack: the game may not find the one of another hairstyle
        own = races.owner(b, n); l = ears_for(b, n, owned); mats = list(dict.fromkeys(m.mat for m in l)); wanted += [(f'chara/human/c{own}/obj/hair/h{n:04}/material/v0001/mt_c{own}h{n:04}_{EARS}{i}.mtrl', x) for i, x in enumerate(mats)]
        for m in l: m.mat = f'/mt_c{own}h{n:04}_{EARS}{mats.index(m.mat)}.mtrl'
        meshes += l
    meshes, dyes = _corrected(meshes, b, n, ops, colour, dyeable, dict(wanted)); kept = [m for m in meshes if m.vc]
    if not kept: raise ValueError(txt('Nothing remains of this hairstyle: keep at least one strand.'))
    return mdl.write(kept, extra['bonebb']), [w for w in wanted if w[0] != w[1]] + dyes, skeleton, notes
def place_of(mat, r, n):
    """Full path of a material. r, n: race and number of the model."""
    k = MATERIAL.match(mat); return f'chara/human/c{k[1]}/obj/hair/h{k[2]}/material/v0001{mat}' if k else mat.lstrip('/')
def _corrected(meshes, b, n, ops, colour, dyeable, copied):
    """The meshes with the corrections, and [(material of the second colour, material that it copies)]. copied: {material: the one that it copies}"""
    if not ops and dye.plain(*colour, ops): return meshes, []
    from . import retouch
    at = {m.mat: place_of(m.mat, b, n) for m in meshes}; takes = {mat for mat, p in at.items() if dyeable(p, copied.get(p, p))}; own = races.owner(b, n); r = {}; meshes = retouch.hairstyle(meshes, b, ops, *colour, takes)
    for m in meshes:
        if m.mat in at: continue
        c = dye.NAME.search(m.mat)[1]; plain = dye.NAME.sub('.mtrl', m.mat); old = at[plain]
        if not MATERIAL.match(plain): m.mat = f'/mt_c{own}h{n:04}_{plain.split("/")[-1][:-5].removeprefix("mt_")}_dye{c}.mtrl'       # the game writes the folder itself
        r[place_of(m.mat, b, n)] = copied.get(old, old)
    return meshes, [(new, old) for new, old in r.items()]
def adjust(raw, b, h, length=None, ops=(), colour=('strands', False), dyeable=lambda new, old: False):
    """A hairstyle on the race it was made for, with the corrections only: its bones and its materials stay as they are. Returns (model, materials of the second colour)."""
    meshes, extra = mdl.read(raw)
    if length not in (None, 1):
        for m in meshes:
            if m.vc: m.set(0, shorten(m.P, b, length))
    meshes, dyes = _corrected(meshes, b, h, ops, colour, dyeable, {}); kept = [m for m in meshes if m.vc]
    if not kept: raise ValueError(txt('Nothing remains of this hairstyle: keep at least one strand.'))
    return mdl.write(kept, extra['bonebb']), dyes
