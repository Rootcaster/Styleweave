"""Corrections by hand, after a hairstyle, a makeup or a tattoo was given to a race. Each one is a small dictionary, in metres, at a place of the new head or of the dummy: it is the same for every option of the mod, for the preview and for the pack.

Hair: its points move. Makeup and tattoos: the drawing slides over the skin, which stays as it is."""
from functools import lru_cache
import numpy as np
from PIL import Image
from . import dye, geo, hair, makeup, races, skin
# key: (name, when to use it)
TOOLS = {
    'ears': ('Clear the ears', 'Move the hair that goes through the ears behind them or in front of them.'),
    'skull': ('Lift off the skin', 'Raise the hair that sinks into the head, the neck or the body.'),
    'drag': ('Move with the mouse', 'Press on the result and drag.'),
    'smooth': ('Smooth', 'Rub the hair to even out bumps and points.'),
    'erase': ('Erase', 'Rub what you want to remove.'),
    'lock': ('Remove a strand', 'Click a strand to take it off whole.'),
    'dye': ('Colour brush', 'Rub the hair to spread the second colour.'),
    'undye': ('Colour eraser', 'Rub the hair to take the second colour off.'),
    'fill': ('Paint bucket', 'Click a strand to give it the second colour whole.'),
    'move': ('Move', 'Exact move, in millimetres.'),
    'turn': ('Turn', 'Turn in the three directions.'),
    'size': ('Size', 'Width, height and depth, separately.'),
    'volume': ('Volume', 'Move the hair away from the head, or bring it closer.'),
    'grow': ('Size', 'Enlarge or shrink the drawing around a point.'),
    'spin': ('Turn', 'Turn the drawing around a point.'),
}
GROUPS = dict(hair={'Usual corrections': ('ears', 'skull'), 'With the mouse': ('drag', 'smooth', 'erase', 'lock'), 'Second colour': dye.TOOLS, 'Shape': ('move', 'turn', 'size', 'volume')},
              makeup={'With the mouse': ('drag', 'erase'), 'Place of the drawing': ('move', 'grow', 'spin')}); GROUPS['tattoo'] = GROUPS['makeup']
RUBBED = 'smooth', 'erase', *dye.BRUSHES       # tools that follow the mouse
SIDES = ('behind', 'Behind the ears'), ('front', 'In front of the ears'), ('auto', 'Each strand on its side')


def _fall(d): u = np.clip(d, 0, 1); return (1 - u * u) ** 2
def _both(o):
    """The place of the correction, and its reflection if it is asked for."""
    return [1, -1] if o.get('mirror') else [1]
def _near(P, o, m=1): return _fall(np.linalg.norm(P - np.array(o['at']) * [m, 1, 1], axis=1) / o['r']) * _share(P, o, m)
def _share(P, o, m):
    """With the other side corrected too, each half follows its own centre: added up, they would count twice near the middle."""
    if not o.get('mirror'): return 1.
    x = o['at'][0] * m; u = np.clip(.5 + .5 * P[:, 0] * np.sign(x) / max(abs(x), 1e-4), 0, 1); return u * u * (3 - 2 * u)
def _path(P, o, m=1):
    """How much a rubbed line touches each point."""
    w = np.zeros(len(P)); L = np.array(o['path'], float).reshape(-1, 3) * [m, 1, 1]
    for a, b in zip(L[:-1] if len(L) > 1 else L, L[1:] if len(L) > 1 else L):
        d = b - a; t = np.clip((P - a) @ d / max(d @ d, 1e-12), 0, 1); w = np.maximum(w, _fall(np.linalg.norm(P - a - t[:, None] * d, axis=1) / o['r']))
    return w
SPOTS = np.array([(a, b, 4 - a - b) for a in range(5) for b in range(5 - a)]) / 4       # places looked at in each triangle
def _under(P, T, o, m=1):
    """How much a rubbed line covers each triangle. One that is under the line counts whole: those of the game are often larger than the brush, and none of their corners would be reached."""
    L = np.array(o['path'], float).reshape(-1, 3) * [m, 1, 1]; w = np.zeros(len(T)); q = P[T]; k = np.flatnonzero((q.min(1) < L.max(0) + o['r']).all(1) & (q.max(1) > L.min(0) - o['r']).all(1)); q = q[k]
    if not len(k): return w
    s = np.minimum(_path(np.einsum('sk,nkc->nsc', SPOTS, q).reshape(-1, 3), o, m) * 2, 1).reshape(len(k), -1).mean(1); a, b, c = q[:, 0], q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; n = np.cross(b, c); d = np.maximum((n * n).sum(1), 1e-24)
    for x in L: v = x - a; y, z = (np.cross(v, c) * n).sum(1) / d, (np.cross(b, v) * n).sum(1) / d; s[(np.abs((v * n).sum(1)) < 1e-3 * np.sqrt(d)) & (y > -1e-3) & (z > -1e-3) & (y + z < 1.001)] = 1       # less than a millimetre away
    w[k] = s; return w
def _turning(degrees):
    r = np.eye(3)
    for axis, g in enumerate(np.radians(degrees)): c, s = np.cos(g), np.sin(g); i, j = (axis + 1) % 3, (axis + 2) % 3; m = np.eye(3); m[i, i] = m[j, j] = c; m[i, j], m[j, i] = -s, s; r = m @ r
    return r


# ---------- hair
@lru_cache(None)
def middle(r):
    """Middle of the skull of a race."""
    skin_, iris = races.face(r, hair._faces(r)[0]); P = np.concatenate([m.P for m in skin_]); y = np.concatenate([m.P for m in iris])[:, 1].mean(); top = P[P[:, 1] > y]; return np.array([0, y, (top[:, 2].min() + top[:, 2].max()) / 2])
@lru_cache(None)
def body_under(r): ms = [m for l in skin.figure(r) for m in l]; n = np.cumsum([0] + [m.vc for m in ms]); return geo.Surface(np.concatenate([m.P for m in ms]), np.concatenate([m.tris + k for m, k in zip(ms, n)]), h=.05)
@lru_cache(None)
def ears_of(r):
    """The ears of the face of a race, one mesh for each side: [(points, triangles)]. Empty when they are elsewhere."""
    P, T, n = [], [], 0
    for m in races.face(r, hair._faces(r)[0])[0]:
        k = np.zeros(len(m.tris), bool)
        for a, c, names in m.subs:
            if 'atr_mim' in names or r in makeup.HROTHGAR and names == ['atr_top']: k[a:a + c] = True
        if k.any(): P.append(m.P); T.append(m.tris[k] + n); n += m.vc
    if not P: return []
    P, T = np.concatenate(P), np.concatenate(T); r = []
    for s in (1, -1):
        t = T[P[T].mean(1)[:, 0] * s > 0]; u, i = np.unique(t, return_inverse=True)
        if len(t): r.append((P[u], i.reshape(-1, 3)))
    return r


def _ear_push(P, F, o, r):
    """Move of each point that crosses an ear. Every strand goes to one side of it, whole: half in front and half behind, it would still go through."""
    D = np.zeros((len(P), 3)); gap = o['amount'] / 1000; piece = F.lab[F.w]
    for E, T in ears_of(r):
        c = E.mean(0); _, _, V = np.linalg.svd(E - c, full_matrices=False); n = V[2] * (1 if V[2][2] > 0 else -1); u, v = V[0], V[1]; S = geo.scatter(E[T], .001).astype(float) - c; cell = .002; a = np.c_[S @ u, S @ v]; low = a.min(0) - .012; size = np.ceil((a.max(0) + .012 - low) / cell).astype(int) + 1
        at = lambda x: tuple(np.clip(((x - low) / cell).astype(int), 0, size - 1).T); back, front = np.full(size, np.inf), np.full(size, -np.inf); np.minimum.at(back, at(a), S @ n); np.maximum.at(front, at(a), S @ n)
        for _ in range(3):       # a little around the ear too
            for x, f, away in ((back, np.minimum, np.inf), (front, np.maximum, -np.inf)):
                y = np.pad(x, 1, constant_values=away); x[:] = f.reduce([y[1:-1, 1:-1], y[:-2, 1:-1], y[2:, 1:-1], y[1:-1, :-2], y[1:-1, 2:]])
        behind = None
        for turn in range(5 if o['side'] == 'behind' else 2):       # what followed a strand may in turn be in the ear
            X = P + D - c; q = np.c_[X @ u, X @ v]; h = X @ n; inside = ((q > low) & (q < low + (size - 1) * cell)).all(1); i = at(q); b, f = back[i], front[i]; inside &= np.isfinite(b); b, f = np.where(inside, b, 0), np.where(inside, f, 0); reach = .03 if turn == 0 else gap * .9
            if behind is None:
                near = inside & (h > b - gap) & (h < f + gap); k = F.lab.max() + 1; behind = ~(np.bincount(piece[near], (h - (b + f) / 2)[near], k) >= 0)[piece] if o['side'] == 'auto' else np.full(len(P), o['side'] == 'behind')
                if o['side'] == 'auto': reach = gap
            near = inside & np.where(behind, (h > b - gap * .9) & (h < f + reach), (h < f + gap * .9) & (h > b - reach))
            if not near.any(): break
            push = np.where(near, np.where(behind, b - gap - h, f + gap - h), 0); push = np.where(behind, np.minimum(push, 0), np.maximum(push, 0)); H = np.zeros(F.n); np.maximum.at(H, F.w, np.abs(push)); H = F.slope(H, F.average(P), .3, 60); H = np.maximum(F.smooth_out(H, 3), 0); np.maximum.at(H, F.w, np.abs(push)); D += (np.where(behind, -1, 1) * H[F.w])[:, None] * n
    return D


class Hair:
    """The hair of a model as a single cloth, on which the corrections are replayed. fixed: points that stay, the ears of the Miqo'te."""
    def __init__(self, parts, r, fixed=None, UV=None):
        """parts: [(points, triangles)]. UV: places in the picture, one list for each part, to tell the strands apart"""
        self.even = self.known = None; self.UV = UV; self.r = r; self.at = np.cumsum([0] + [len(P) for P, _ in parts]); self.P = np.concatenate([P for P, _ in parts]) if parts else np.zeros((0, 3)); self.T = np.concatenate([t + k for (_, t), k in zip(parts, self.at)]) if parts else np.zeros((0, 3), int); self.of = np.repeat(np.arange(len(parts)), [len(t) for _, t in parts]); self.fixed = np.zeros(len(self.P), bool) if fixed is None else fixed; self.F = geo.Fabric(self.P, self.T) if len(self.T) else None
    def moved(self, P, o, kept):
        """Points after one correction, and triangles that remain."""
        t = o['tool']; D = np.zeros_like(P); F = self.F
        if t == 'drag':
            for m in _both(o): D += _near(P, o, m)[:, None] * (np.array(o['amount']) * [m, 1, 1])
        elif t in ('move', 'turn', 'size', 'volume'):
            for m in _both(o) if 'at' in o else [1]:
                c = np.array(o['at']) * [m, 1, 1] if 'at' in o else middle(self.r) if t in ('turn', 'size') else None; w = _near(P, o, m) if 'at' in o else np.ones(len(P))
                if t == 'move': d = np.array(o['amount']) / 1000 * [m, 1, 1]
                elif t == 'turn': d = (P - c) @ _turning(np.array(o['amount']) * [1, m, m]).T + c - P
                elif t == 'size': d = (P - c) * np.array(o['amount']) / 100
                else: k = middle(self.r); y = np.maximum(P[:, 1], k[1]); d = geo.unit(P - np.c_[np.zeros(len(P)), np.where(P[:, 1] < k[1], P[:, 1], k[1]), np.full(len(P), k[2])]) * o['amount'] / 1000
                D += w[:, None] * d
        elif t == 'ears': D = _ear_push(P, F, o, self.r)
        elif t == 'skull':
            gap = o['amount'] / 1000; up = np.zeros(len(P)); way = np.zeros((len(P), 3))
            for S in [hair._head(self.r, f) for f in hair._faces(self.r)] + [body_under(self.r)]: e, d, i = S.signed_distance(P); x = np.where(np.isfinite(e) & (d < .05) & (e > -.03), gap - e, 0); m = x > up; up[m] = x[m]; way[m] = S.N[np.maximum(i, 0)][m]
            if up.any(): H = np.zeros(F.n); np.maximum.at(H, F.w, up); n = geo.unit(F.smooth_out(F.average(way * up[:, None]), 4)); H = F.slope(H, F.average(P), .25, 30); D = (n * H[:, None])[F.w]
        elif t == 'smooth':
            w = np.max([_path(P, o, m) for m in _both(o)], 0) * o['amount'] / 100; 
            if self.even is None or self.even[0] is not P: V = F.average(P); self.even = P, (F.smooth_out(V, 25) - V)[F.w]       # kept while the mouse rubs
            D = self.even[1] * w[:, None]
        elif t == 'erase': kept = kept & ~(np.max([_path(P[self.T].mean(1), {**o, 'r': o['r']}, m) for m in _both(o)], 0) > .3) | self.fixed[self.T].any(1)
        elif t == 'lock':
            C = P[self.T].mean(1); live = kept & ~self.fixed[self.T].any(1)
            for m in _both(o):
                if live.any(): d = np.linalg.norm(C - np.array(o['at']) * [m, 1, 1], axis=1); d[~live] = 9; i = int(d.argmin()); kept = kept & (F.lab[F.w[self.T[:, 0]]] != F.lab[F.w[self.T[i, 0]]]) if d[i] < .03 else kept
        D[self.fixed] = 0; return P + D, kept
    def replay(self, ops):
        P, kept = self.P, np.ones(len(self.T), bool); self.touched = []
        for o in ops:
            if o['tool'] in dye.TOOLS: len(P) and self.touched.append(self.rubbed(P, o)); continue
            if len(self.T): P, kept = self.moved(P, o, kept)
        return P, kept
    def rubbed(self, P, o):
        """How much the colour brush reaches each point, or the eraser and the bucket each triangle, and whether it takes the colour off."""
        if o['tool'] == 'fill': return np.max([self.strand(P, o, m) for m in _both(o)], 0)[:, None].astype(float) * o['amount'] / 100, bool(o.get('off'))
        if o['tool'] == 'undye': return np.max([_under(P, self.T, o, m) for m in _both(o)], 0)[:, None], True
        return np.minimum(np.max([_path(P, o, m) for m in _both(o)], 0) * 2, 1) * o['amount'] / 100, bool(o.get('off'))
    def strands(self):
        """Number of the strand of each triangle. The hair of the game is sewn in one piece: the seams of the picture part its strands too. Two layers laid on each other are the same strand."""
        if self.known is None:
            key = np.round(self.P / 1e-5); at = np.repeat(np.arange(len(self.at) - 1), np.diff(self.at)); key = np.c_[key, at] if self.UV is None else np.c_[key, at, np.round(np.concatenate(self.UV) / 5e-4)]
            t = np.unique(key.astype(np.int64), axis=0, return_inverse=True)[1].ravel()[self.T]; l = geo.pieces(int(t.max()) + 1, np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])[t[:, 0]]; same = np.unique(np.sort(self.F.w[self.T], 1), axis=0, return_inverse=True)[1].ravel(); o = np.argsort(same, kind='stable'); k = same[o][:-1] == same[o][1:]; self.known = geo.pieces(int(l.max()) + 1, l[o[:-1][k]], l[o[1:][k]])[l]
        return self.known
    def strand(self, P, o, m=1):
        """Triangles of the strand at the place of the correction. None if the hair is further than 3 cm."""
        x = np.array(o['at']) * [m, 1, 1]; none = np.zeros(len(self.T), bool)
        if not len(self.T): return none
        q = P[self.T]; k = np.flatnonzero((q.min(1) < x + .03).all(1) & (q.max(1) > x - .03).all(1) & ~self.fixed[self.T].any(1)); q = q[k]
        if not len(k): return none
        d = np.linalg.norm(np.einsum('sk,nkc->nsc', SPOTS, q) - x, axis=2).min(1); a, b, c = q[:, 0], q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; n = np.cross(b, c); s = np.maximum((n * n).sum(1), 1e-24); v = x - a; y, z = (np.cross(v, c) * n).sum(1) / s, (np.cross(b, v) * n).sum(1) / s; on = (y > -1e-3) & (z > -1e-3) & (y + z < 1.001); d[on] = np.minimum(d, np.abs((v * n).sum(1)) / np.sqrt(s))[on]; i = int(d.argmin())
        return self.strands() == self.strands()[k[i]] if d[i] < .03 else none
    def dyed(self, touched, mode='strands', swap=False, takes=None):
        """Amount of second colour of each triangle, one list for each part. takes: can each part have it? All by default. The ears of the Miqo'te keep their own."""
        r = dye.amounts(self.P, self.T, self.F.lab[self.F.w], touched, mode, swap) if len(self.T) else np.zeros(0, int); r[self.fixed[self.T].any(1)] = dye.OWN
        if takes is not None: r[~np.array(takes, bool)[self.of]] = dye.OWN
        return [r[self.of == k] for k in range(len(self.at) - 1)]
    def parts(self, P, kept): return [(P[a:b], kept[self.of == k]) for k, (a, b) in enumerate(zip(self.at, self.at[1:]))]


def hairstyle(meshes, r, ops, mode='strands', swap=False, takes=()):
    """The meshes of a model already fitted to race r, with the corrections. takes: materials that can have the second colour."""
    meshes = [m for m in meshes if m.vc]
    plain = dye.plain(mode, swap, ops)
    if not meshes or not ops and plain: return meshes
    fixed = np.concatenate([_ear_points(m) if r in hair.CATS else np.zeros(m.vc, bool) for m in meshes]); H = Hair([(m.P, m.tris) for m in meshes], r, fixed, [m.UV for m in meshes]); P, kept = H.replay(ops); out = []; colours = [None] * len(meshes) if plain else H.dyed(H.touched, mode, swap, [m.mat in takes for m in meshes])
    for m, (Q, k), c in zip(meshes, H.parts(P, kept), colours):
        if not k.any(): continue
        if np.abs(Q - m.P).max() > 1e-7:
            w = geo.weld_vertices(m.P); before, after = geo.normals_of(m.P, m.tris, w), geo.normals_of(Q, m.tris, w); N = m.N; m.set(0, Q); m.set(3, geo.unit(N + after - before))       # the author's shading, turned as the shape was
        if c is None or (c == dye.OWN).all(): out.append(m if k.all() else hair._only(m, k)); continue
        for x in np.unique(c[k]).tolist(): p = hair._only(m, k & (c == x)); p.mat = dye.renamed(m.mat, x); out.append(p)       # one mesh for each amount
    return out
def _ear_points(m): k = np.zeros(m.vc, bool); k[np.unique(m.tris[hair.ears(m)])] = True; return k


# ---------- drawings on the skin
def _finer(P, T, *more, longest=.01):
    """Large triangles cut in four until their edges are short: the closest centre is then the right triangle."""
    l = [P, *more]
    for _ in range(4):
        q = l[0][T]; big = np.linalg.norm(q - np.roll(q, 1, 1), axis=2).max(1) > longest
        if not big.any(): break
        t = T[big]; n = len(l[0]); k = len(t); a, b, c = (n + np.arange(k) + d * k for d in range(3)); l = [np.concatenate([x, *((x[t[:, i]] + x[t[:, (i + 1) % 3]]) / 2 for i in range(3))]) for x in l]; T = np.concatenate([T[~big], np.c_[t[:, 0], a, c], np.c_[a, t[:, 1], b], np.c_[c, b, t[:, 2]], np.c_[a, b, c]])
    return l[0], T, *l[1:]
GRID = 512       # places computed on each side of a texture; in between, the slide is even
def _ready(body, n, side, one):
    r, has = skin.raster(body, n, side); T = body['T'][(np.ptp(body['UV'][body['T']], axis=1) < .5).all(1)]; V = body['P'][T]; T = T[np.linalg.norm(np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]), axis=1) > 1e-10]
    if one: T = T[body['P'][T].mean(1)[:, 0] * side > -.002]
    P = body['P']; outside = np.ones(int(has.sum()), bool); c = body.get('middle')
    if c is not None:       # a head: only what is seen from outside, laid on a ball, where the mouth and the eyes have no depth
        far = np.zeros((181, 361)); bin_ = lambda x: (np.degrees(np.arccos(np.clip(x[:, 1] / np.linalg.norm(x, axis=1), -1, 1))).astype(int), (np.degrees(np.arctan2(x[:, 0], x[:, 2])) + 180).astype(int)); q = geo.scatter(P[T], .0015) - c; np.maximum.at(far, bin_(q), np.linalg.norm(q, axis=1)); seen = lambda x: np.linalg.norm(x - c, axis=1) > far[bin_(x - c)] - .004
        outside = seen(r[has][:, :3].astype(float)); T = T[seen(P[T].mean(1))]
    V, T, U, L = _finer(P, T, body['UV'], skin.limbs(body['W'], body['bones']), longest=.01 if c is None else .005); B = V if c is None else c + .1 * geo.unit(V - c); return has, r[has], V, U, geo.Surface(B, T, L, .03), B, outside
def slide(body, ops, n=GRID, side=1):
    """For each place of the texture of a body or a face (n x n), the place from which the drawing comes once corrected, and the share of it that is kept. None if nothing changes. body: dict(P, T, UV, W, bones), as in skin.py."""
    ops = [o for o in ops if o['tool'] in ('drag', 'move', 'grow', 'spin', 'erase')]
    if not ops: return None
    kept = body.setdefault('_slide', {}); one = skin.mirrored(body)
    if (n, side) not in kept: kept.clear(); kept[n, side] = _ready(body, n, side, one)
    has, q, V, U, S, B, outside = kept[n, side]; ball = body.get('middle'); P, N, G = q[:, :3].astype(float), geo.unit(q[:, 3:6].astype(float)), q[:, 6:].copy(); X = P.copy(); N0 = N.copy(); keep = np.ones(len(P))
    def onto(X, who):
        """On the skin again: (points, places in the texture)."""
        if not len(X): return X, np.zeros((0, 2)), np.zeros(0, bool)
        if ball is not None: X = ball + .1 * geo.unit(X - ball)
        _, _, j = S.signed_distance(X, (lambda i, k: np.ones(len(k), bool)) if ball is not None else lambda i, k: ((G[who][i] * S.G[k]).sum(1) > .1) & ((N[who][i] * S.N[k]).sum(1) > .2)); ok = j >= 0; t = S.I[np.maximum(j, 0)]; N[who[ok]], G[who[ok]] = S.N[j[ok]], S.G[j[ok]]; q = B[t]; b, c = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; x = X - q[:, 0]; bb, cc, bc, xb, xc = (b * b).sum(1), (c * c).sum(1), (b * c).sum(1), (x * b).sum(1), (x * c).sum(1); D = np.maximum(bb * cc - bc * bc, 1e-18); y, z = np.clip((cc * xb - bc * xc) / D, -.7, 1.7), np.clip((bb * xc - bc * xb) / D, -.7, 1.7); W = np.stack([1 - y - z, y, z], 1)
        if ball is not None: gone = np.linalg.norm(np.einsum('nc,nck->nk', W, q) - X, axis=1) > .0015; keep[who[gone | ~ok]] = 0; ok = ok & ~gone       # an eye, or the inside of the mouth: nothing is drawn there
        return np.where(ok[:, None], np.einsum('nc,nck->nk', W, V[t]), X), np.einsum('nc,nck->nk', W, U[t]), ok
    moved = np.zeros(len(P), bool)
    def go(d):
        k = np.flatnonzero((np.linalg.norm(d, axis=1) > 1e-6) & outside & (keep > 0))
        if len(k): X[k], _, _ = onto(X[k] + d[k], k); moved[k] = True
    def lay(x):
        if ball is not None: i = int((geo.unit(V - ball) @ geo.unit((x - ball)[None])[0]).argmax()); return ball + geo.unit((x - ball)[None])[0] * np.linalg.norm(V[i] - ball)
        i = int(np.linalg.norm(S.P - x, axis=1).argmin()); return x - ((x - S.P[i]) @ S.N[i]) * S.N[i]
    core = lambda X, c, o, m: _fall(np.clip(np.linalg.norm(X - c, axis=1) / o['r'] * 1.35 - .35, 0, 1)) * _share(X, o, m)       # the middle moves without being deformed
    for o in reversed(ops):       # from the result back to the drawing
        sides = [(np.sign(o['at'][0] if 'at' in o else o['path'][0][0]) or side) * side if 'at' in o or 'path' in o else 1] if one else _both(o); t = o['tool']
        for m in sides:
            if t == 'erase': keep *= 1 - _path(X, o, m) ** .5 * o['amount'] / 100; continue
            c = np.array(o['at']) * [m, 1, 1] if 'at' in o else None
            if t in ('drag', 'move'):
                v = np.array(o['amount'], float) * [m, 1, 1] * (1 if t == 'drag' else .001)
                if c is None: go(np.tile(-v, (len(X), 1))); continue
                steps = int(np.clip(np.ceil(np.linalg.norm(v) / o['r'] / .25), 1, 12)); way = [c]
                for _ in range(steps): way.append(lay(way[-1] + v / steps))       # the middle follows the skin
                for a, b in zip(way[-2::-1], way[:0:-1]):       # little by little
                    w = core(X, (a + b) / 2, o, m)
                    for _ in range(3): w = core(X - w[:, None] * (b - a), a, o, m)
                    go(-w[:, None] * (b - a))
                continue
            w = np.ones(len(X)) if c is None else core(X, c, o, m); c = c if c is not None else X.mean(0) * [0, 1, 1]; x = X - c
            if t == 'grow': y = x * (1 / (1 + w * o['amount'] / 100) - 1)[:, None]; go(y)
            else: ax = N0[int(np.linalg.norm(P - c, axis=1).argmin())]; g = np.radians(-o['amount'] * m) * w; go(x * np.cos(g)[:, None] + np.cross(ax, x) * np.sin(g)[:, None] + ax * ((x @ ax) * (1 - np.cos(g)))[:, None] - x)
    at = np.stack(np.meshgrid((np.arange(n) + .5) / n, (np.arange(n) + .5) / n), -1).reshape(-1, 2); where = np.flatnonzero(has)
    if moved.any(): k = np.flatnonzero(moved); _, uv, ok = onto(X[k], k); at[where[k[ok]]] = uv[ok]
    K = np.ones(n * n); K[where] = keep; at, _ = skin.spread(at.reshape(n, n, 2), has.reshape(n, n), 6); return at.astype('f4'), K.reshape(n, n).astype('f4')


def redraw(done, own, moved, kind='base'):
    """done: texture for the new face or body; own: its bare skin; moved: slide(). Only what was added to the skin moves."""
    if moved is None: return done
    at, keep = moved; h, w = done.shape[:2]; own = makeup.size(own.astype('f4'), w, h); D = done.astype('f4') - own; r = np.empty_like(done); turn = skin.turns(at).astype('f4') if kind == 'norm' else None
    for y in range(0, h, 256):
        rows = range(y, min(y + 256, h)); A = np.clip(makeup.fine(at, w, h, rows), 0, 1); G = np.stack(np.meshgrid((np.arange(w) + .5) / w, (np.array(rows) + .5) / h), -1).astype('f4'); d = makeup.look(D, A)
        if turn is not None: t = makeup.look(turn, G); a, b = d[..., 0].copy(), d[..., 1].copy(); d[..., 0], d[..., 1] = t[..., 0] * a + t[..., 1] * b, t[..., 2] * a + t[..., 3] * b
        else: u = np.clip((np.abs(d[..., :3]).max(2, keepdims=True) - 6) / 34, 0, 1); d += u * u * (3 - 2 * u) * (makeup.look(own, A) - own[rows.start:rows.stop])       # a strong colour arrives as it is, a light shade tints the skin that it reaches
        r[rows.start:rows.stop] = np.clip(own[rows.start:rows.stop] + d * makeup.look(keep[..., None], G) + .5, 0, 255)
    return r


@lru_cache(8)
def face(r, f): P, UV, W, names, T = makeup._skin(r, f); return dict(P=P, T=T, UV=np.mod(UV, 1.0000001), W=W, bones=names, race=r, middle=middle(r))
def on_dummy(bodies, name, who, race):
    """A body with the shape of the dummy of the previews, where the corrections of a tattoo are placed."""
    kept = bodies.__dict__.setdefault('on_dummy', {})
    if (name, race) not in kept: b = bodies.body(name); kept[name, race] = dict(b, P=skin.bring(b, skin.mannequin(race)))
    return kept[name, race]


# ---------- the same corrections elsewhere
def for_race(ops, a, b):
    """Corrections of a head of race a, for a head of race b."""
    if a == b: return [dict(o) for o in ops]
    M = races.matrix('j_kao', a, b); k = float(np.cbrt(abs(np.linalg.det(M[:3, :3])))); r = []
    for o in ops:
        o = dict(o)
        if 'at' in o: o['at'] = (M[:3, :3] @ o['at'] + M[:3, 3]).round(5).tolist()
        if 'path' in o: o['path'] = (np.array(o['path']).reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]).round(5).tolist()
        if 'r' in o: o['r'] = round(o['r'] * k, 5)
        if o['tool'] == 'drag': o['amount'] = (M[:3, :3] @ o['amount']).round(6).tolist()
        r.append(o)
    return r
