"""A hairstyle of a mod, given to a race for which it was not made."""
import re
from functools import lru_cache
import numpy as np
from . import geo, mdl, races
KEY = re.compile(r'^chara/human/c(\d{4})/obj/hair/h(\d{4})/model/c\1h\2_hir\.mdl$')
MATERIAL = re.compile(r'^/mt_c(\d{4})h(\d{4})_(.+)\.mtrl$')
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


def convert(raw, a, b, h, number=None, length=None):
    """raw: model of race a, hairstyle h. Returns (model for race b, [(material needed, material of the mod it copies)], skeleton needed or None, notes). number: new number of the hairstyle, the same by default. length: 1 is the usual one for this race."""
    n = number or h; meshes, extra = mdl.read(raw); notes = {}; wanted = []; P = [m.P for m in meshes]; Q = []; every = sorted({o for m in meshes for o in m.bones if o.startswith('j_ex_')})
    for m in meshes:
        W = m.weights(); q, L = races.move(m.P, W, m.bones, a, b) if m.vc and m.bones else (m.P, np.tile(np.eye(3), (m.vc, 1, 1))); Q.append(q)
        if m.vc:
            N = geo.unit(np.einsum('vij,vj->vi', np.linalg.inv(L).transpose(0, 2, 1), m.N)); m.set(3, N)
            if len(m.base): m.delta = np.einsum('vij,vj->vi', L[m.base], m.delta)
    p, q = np.concatenate(P), np.concatenate(Q); at = np.cumsum([0] + [len(x) for x in Q]); T = np.concatenate([m.tris + k for m, k in zip(meshes, at)])
    k = usual_length(a, b) * (length or 1)
    if k != 1: q = shorten(q, b, k)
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
        now = races.hair_skeletons().get((b, n)); fits = lambda s: s is not None and (x := races.skeleton_bones(b, s)) is not None and set(every) <= x
        if not fits(now):
            tries = [int(o[6:10]) for o in every] + [races.hair_skeletons().get((a, h))]; skeleton = next((s for s in dict.fromkeys(tries) if fits(s)), None)
            if skeleton is None:       # no skeleton of this race knows these bones: the hair follows the head, without moving on its own
                notes['still'] = every
                for m in meshes:
                    if m.vc and set(m.bones) & set(every):
                        W = m.weights(); keep = [o for o in m.bones if o not in every]; names = keep if 'j_kao' in keep else [*keep, 'j_kao']; V = np.zeros((m.vc, len(names))); V[:, :len(keep)] = W[:, [m.bones.index(o) for o in keep]]; V[:, names.index('j_kao')] += W[:, [m.bones.index(o) for o in m.bones if o in every]].sum(1); m.set_weights(names, V)
    return mdl.write([m for m in meshes if m.vc], extra['bonebb']), [w for w in wanted if w[0] != w[1]], skeleton, notes
