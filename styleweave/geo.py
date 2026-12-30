"""NumPy geometry: neighbours, welding, smoothing, signed distances."""
import threading
import numpy as np
from concurrent.futures import ThreadPoolExecutor
_run = ThreadPoolExecutor(6); _here = threading.local()
PAIRS = 1_000_000       # compared at once by each of the threads: about 100 MB


def interruptible(tick, f):
    """f(), with tick() called often from this thread: it raises an exception to stop there. The results are the same."""
    _here.tick = tick
    try: return f()
    finally: del _here.tick
def _pause(): getattr(_here, 'tick', int)()


def blocks(n, step): return [slice(i, min(i + step, n)) for i in range(0, n, step)]


def par(f, n, step=1500):
    """Apply f(slice) in parallel and join the results."""
    r = list(_run.map(f, blocks(n, step))) if n else [f(slice(0, 0))]
    return tuple(np.concatenate(x) for x in zip(*r)) if isinstance(r[0], tuple) else np.concatenate(r)


def d2(A, B):
    _pause(); A = np.asarray(A, np.float32); B = np.asarray(B, np.float32)
    return np.maximum((A * A).sum(1)[:, None] + (B * B).sum(1)[None] - 2 * A @ B.T, 0)


def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Grid:
    """Nearest points within a radius: sorted cells. The 27 cells around a point are 9 columns of 3 cells that follow each other, visited from the centre outwards."""
    COLUMNS = np.array(sorted(((a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)), key=lambda c: abs(c[0]) + abs(c[1])))

    def __init__(self, P, h):
        self.P = np.asarray(P, float); self.h = h; self.finer = None; self.last = False; self.o = self.P.min(0) - h if len(P) else np.zeros(3)
        c = ((self.P - self.o) / h).astype(np.int64); self.dim = (c.max(0) + 3) if len(P) else np.ones(3, int)
        k = (c[:, 0] * self.dim[1] + c[:, 1]) * self.dim[2] + c[:, 2]; self.order = np.argsort(k, kind='stable'); self.keys = k[self.order]; self.sorted = self.P[self.order]

    def _columns(self, Q):
        """For each column: rows of Q, and the range [a, a + n) of sorted points to look at."""
        c = np.floor((Q - self.o) / self.h).astype(np.int64); lo = np.maximum(c[:, 2] - 1, 0); hi = np.minimum(c[:, 2] + 1, self.dim[2] - 1); z = lo <= hi
        for d in self.COLUMNS:
            e = c[:, :2] + d; ok = np.flatnonzero(z & (e >= 0).all(1) & (e < self.dim[:2]).all(1)); k = (e[ok, 0] * self.dim[1] + e[ok, 1]) * self.dim[2]
            a = np.searchsorted(self.keys, k + lo[ok], 'left'); n = np.searchsorted(self.keys, k + hi[ok], 'right') - a; m = n > 0; yield ok[m], a[m], n[m]

    def _shares(self, Q):
        """Points of Q to handle together: 1500, or fewer where the fabric is so dense that their pairs would fill the memory."""
        n = np.zeros(len(Q), np.int64); r = []       # the longest column of each point: the columns are compared one after the other
        for rows, _, k in self._columns(Q): n[rows] = np.maximum(n[rows], k)
        for s in blocks(len(Q), 1500):
            t = np.cumsum(n[s]); parts = int(t[-1] // PAIRS) + 1; cuts = [s.start, *(s.start + np.unique(np.searchsorted(t, np.arange(1, parts) * (t[-1] / parts)))).tolist(), s.stop]; r += [slice(a, b) for a, b in zip(cuts, cuts[1:]) if b > a]
        return r

    def closest(self, Q, allow=None):
        """Index of the nearest point (-1 if none) and distance. allow(i, j) -> mask of permitted pairs."""
        _pause()
        Q = np.asarray(Q, float)
        if not self.last and len(Q) > 200 and len(self.P) > 200:      # first very close: a point found within h/4, then h/2, is necessarily the nearest
            if self.finer is None:
                self.finer = [Grid(self.P, self.h / 4), Grid(self.P, self.h / 2)]
                for g in self.finer: g.last = True
            idx = np.full(len(Q), -1); dist = np.full(len(Q), np.inf); r = np.arange(len(Q))
            for g in (*self.finer, self):
                idx[r], dist[r] = g._nearest(Q[r], allow and (lambda i, j, r=r: allow(r[i], j))); r = np.flatnonzero(idx < 0)
                if not len(r): break
            return idx, dist
        return self._nearest(Q, allow)

    def _nearest(self, Q, allow=None):
        idx = np.full(len(Q), -1); best = np.full(len(Q), self.h ** 2)
        def f(sl):
            q = Q[sl]
            for rows, a, n in self._columns(q):
                if not len(rows): continue
                i = np.repeat(rows, n); j = np.repeat(a - np.cumsum(n) + n, n) + np.arange(n.sum()); v = q[i] - self.sorted[j]; d = v[:, 0] ** 2 + v[:, 1] ** 2 + v[:, 2] ** 2
                m = np.flatnonzero(d < best[sl][i])       # only what is closer than the best so far: the costly test comes after
                if not len(m): continue
                i, j, d = i[m] + sl.start, self.order[j[m]], d[m]
                if allow is not None:
                    m = allow(i, j); i, j, d = i[m], j[m], d[m]
                    if not len(i): continue
                first = np.flatnonzero(np.r_[True, i[1:] != i[:-1]]); low = np.minimum.reduceat(d, first); k = np.flatnonzero(d == np.repeat(low, np.diff(np.r_[first, len(i)]))); k = k[np.r_[True, i[k][1:] != i[k][:-1]]]; idx[i[k]] = j[k]; best[i[k]] = d[k]
        for _ in _run.map(f, self._shares(Q)): _pause()
        return idx, np.where(idx < 0, np.inf, np.sqrt(best))


def normals_of(P, T, entry_path=None):
    """Area-weighted vertex normals, welded across seams if a key is given."""
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); w = np.arange(len(P)) if entry_path is None else entry_path
    if entry_path is not None and len(P):       # fabric with two coincident faces: one normal per face, not their zero sum
        v = np.zeros((len(P), 3)); [np.add.at(v, T[:, k], n) for k in range(3)]; r = np.zeros(w.max() + 1, int); r[w[::-1]] = np.arange(len(P))[::-1]; w = 2 * w + ((v * v[r[w]]).sum(1) < 0)
    m = w.max() + 1 if len(w) else 0
    a = np.stack([sum(np.bincount(w[T[:, k]], n[:, c], m) for k in range(3)) for c in range(3)], 1)
    return unit(a)[w]


def weld_vertices(P, eps=1e-5):
    return np.unique(np.round(np.asarray(P) / eps).astype(np.int64), axis=0, return_inverse=True)[1].ravel()


def pieces(n, a, b):
    """Number of the connected piece each of the n points belongs to; a, b: points that are linked."""
    l = np.arange(n)
    while True:
        m = l.copy(); np.minimum.at(m, a, l[b]); np.minimum.at(m, b, l[a]); m = m[m]
        if (m == l).all(): break
        l = m
    return np.unique(l, return_inverse=True)[1].ravel() if n else l


class Fabric:
    """Welded mesh: edges, connected pieces and smoothing of per-vertex fields."""
    def __init__(self, P, T):
        self.w = weld_vertices(P); self.n = self.w.max() + 1 if len(P) else 0; self.rep = np.zeros(self.n, int); self.rep[self.w] = np.arange(len(P))
        t = self.w[T]; e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); e = np.unique(np.sort(e[e[:, 0] != e[:, 1]], 1), axis=0)
        self.a, self.b = (e[:, 0], e[:, 1]) if len(e) else (np.zeros(0, int),) * 2
        self.deg = np.bincount(self.a, minlength=self.n) + np.bincount(self.b, minlength=self.n)
        self.lab = self._pieces(); self.edge = np.zeros(self.n)       # mean length of the edges around each vertex
        if len(self.a): c = np.asarray(P, float)[self.rep]; l = np.linalg.norm(c[self.a] - c[self.b], axis=1); self.edge = (np.bincount(self.a, l, self.n) + np.bincount(self.b, l, self.n)) / np.maximum(self.deg, 1)

    def double(self, T):
        """True if the fabric is modelled as two coincident faces."""
        t = np.sort(self.w[T], 1); return len(t) > 0 and len(np.unique(t, axis=0)) < .8 * len(t)

    def _pieces(self): return pieces(self.n, self.a, self.b)

    def average(self, V):
        V = np.asarray(V, float); V2 = V.reshape(len(V), -1); c = np.maximum(np.bincount(self.w, minlength=self.n), 1)
        return np.stack([np.bincount(self.w, V2[:, k], self.n) / c for k in range(V2.shape[1])], 1).reshape((self.n,) + V.shape[1:])

    def neighbours(self, V):
        V2 = V.reshape(self.n, -1)
        r = np.stack([np.bincount(self.a, V2[self.b, k], self.n) + np.bincount(self.b, V2[self.a, k], self.n) for k in range(V2.shape[1])], 1)
        return r.reshape(V.shape)

    def smooth_out(self, V, rounds, held=0.0):
        """Average with the neighbours, repeated. held (0..1 per vertex) keeps the original value."""
        d = np.maximum(self.deg, 1).reshape((-1,) + (1,) * (V.ndim - 1)); h = np.asarray(held, float)
        h = h.reshape((-1,) + (1,) * (V.ndim - 1)) if h.ndim else h; O = V; only = (self.deg == 0).reshape(d.shape)
        for _ in range(rounds): V = np.where(only, V, h * O + (1 - h) * (.5 * V + .5 * self.neighbours(V) / d))
        return V

    def slope(self, H, P, fall=.12, rounds=12):
        """Heights H per vertex, raised around each high point so that they come down in a gentle slope: pushed alone, a few points would leave a bump. P: where the vertices are."""
        if not len(self.a) or not H.any(): return H
        d = fall * np.linalg.norm(P[self.a] - P[self.b], axis=1)
        for _ in range(rounds):
            m = H.copy(); np.maximum.at(m, self.a, H[self.b] - d); np.maximum.at(m, self.b, H[self.a] - d); done = np.abs(m - H).max() < 1e-6; H = m
            if done: break
        return H


class Surface:
    """Skin or layer: dense points (vertices, midpoints, centres) with normals, for fast signed distances."""
    def __init__(self, P, T, group=None, h=.03):
        w = weld_vertices(P); N = normals_of(P, T, w); a, b, c = T.T; self.triangles = P[T]
        bar = [(a, b, c, (1, 0, 0)), (b, c, a, (1, 0, 0)), (c, a, b, (1, 0, 0)), (a, b, c, (.5, .5, 0)), (b, c, a, (.5, .5, 0)), (c, a, b, (.5, .5, 0)), (a, b, c, (1 / 3,) * 3)]
        self.I = np.concatenate([np.stack([x, y, z], 1) for x, y, z, _ in bar]); self.B = np.concatenate([np.tile(k, (len(T), 1)) for *_, k in bar])
        _, u = np.unique(np.round(np.einsum('nk,nkc->nc', self.B, P[self.I]) / 2e-5).astype(np.int64), axis=0, return_index=True); self.I, self.B = self.I[u], self.B[u]
        self.P = self.mix(P); self.N = unit(self.mix(N)); self.G = None if group is None else self.mix(group); self.h = h; self.g = Grid(self.P, h); self.fine = Grid(self.P, min(h, .014))

    def mix(self, V): return np.einsum('nk,nkc->nc', self.B, V[self.I])

    def signed_distance(self, Q, allow=None, fine=False):
        """(signed gap along the normal, distance, index)."""
        i, d = (self.fine if fine else self.g).closest(Q, allow); j = np.maximum(i, 0); e = ((Q - self.P[j]) * self.N[j]).sum(1); e[i < 0] = np.inf
        return e, d, i


def on_faces(Q, P, T, allow, height, cell=.006):
    """Points lying on a triangle, closer than height: (point, triangle, weights of its corners, signed height), the closest triangle for each point. Exact, whatever the size of the triangles. allow(i, t) -> mask of permitted pairs."""
    F = P[T]; n = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]); size = np.linalg.norm(n, axis=1); good = size > 1e-12; n = n / np.maximum(size, 1e-12)[:, None]; o = np.minimum(Q.min(0), P.min(0)) - 2 * cell
    lo, hi = ((F.min(1) - height - o) / cell).astype(np.int64), ((F.max(1) + height - o) / cell).astype(np.int64); span = hi - lo + 1; many = span.prod(1) * good; t = np.repeat(np.arange(len(T)), many); k = np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many)       # cells crossed by each triangle
    s = span[t]; c = lo[t] + np.stack([k // (s[:, 1] * s[:, 2]), k // s[:, 2] % s[:, 1], k % s[:, 2]], 1); m = np.abs((((c + .5) * cell + o - F[t, 0]) * n[t]).sum(1)) < .87 * cell + height; c, t = c[m], t[m]
    q = ((Q - o) / cell).astype(np.int64); dim = np.maximum(c.max(0, initial=0), q.max(0)) + 1; key = lambda x: (x[:, 0] * dim[1] + x[:, 1]) * dim[2] + x[:, 2]; kt = key(c); r = np.argsort(kt, kind='stable'); kt, t = kt[r], t[r]; kq = key(q); a = np.searchsorted(kt, kq, 'left'); many = np.searchsorted(kt, kq, 'right') - a
    out = []
    for part in np.array_split(np.arange(len(Q)), max(1, int(many.sum() // 2000000) + 1)):
        w = many[part]; i = np.repeat(part, w); j = t[np.repeat(a[part] - np.cumsum(w) + w, w) + np.arange(w.sum())]; v = Q[i] - F[j, 0]; e = (v * n[j]).sum(1); m = (np.abs(e) <= height) & allow(i, j); i, j, v, e = i[m], j[m], v[m], e[m]
        A, B = F[j, 1] - F[j, 0], F[j, 2] - F[j, 0]; N = np.cross(A, B); d = np.maximum((N * N).sum(1), 1e-24); y = (np.cross(v, B) * N).sum(1) / d; z = (np.cross(A, v) * N).sum(1) / d; W = np.stack([1 - y - z, y, z], 1); m = (W > -1e-3).all(1); out.append((i[m], j[m], W[m], e[m]))
    i, j, W, e = (np.concatenate(x) for x in zip(*out)); r = np.lexsort((np.abs(e), i)); r = r[np.unique(i[r], return_index=True)[1]]; return i[r], j[r], W[r], e[r]


def scatter(Q, step):
    """Points spread over triangles (n, 3, 3), no further apart than step."""
    size = np.ceil(np.linalg.norm(Q - np.roll(Q, 1, 1), axis=2).max(1) / step).astype(int).clip(1, 60); r = []
    for k in np.unique(size): B = np.array([(a, b, k - a - b) for a in range(k + 1) for b in range(k + 1 - a)]) / k; r.append(np.einsum('sk,nkc->nsc', B, Q[size == k]).reshape(-1, 3))
    return np.concatenate(r).astype(np.float32)


def screen_points(Q, pixel=.0025):
    """Triangles as a cloud of points dense enough to hide what is behind them, to use the same screen several times."""
    x = scatter(Q, .7 * pixel); return x[np.unique(np.floor(x / (.5 * pixel)).astype(np.int64) @ [1, 1 << 20, 1 << 40], return_index=True)[1]]


def seen_from_outside(p, n, screens, views=60, pixel=.0025, ever_hidden=False):
    """Points p (normals n) that distant viewers can see from at least two sides: a real opening is never visible from a single one. screens: [(triangles or screen_points, how far in front of p they must be)]. ever_hidden: instead, those that the screens hide from at least one side."""
    pts = [(Q if Q.ndim == 2 else screen_points(Q, pixel), gap) for Q, gap in screens]; seen = np.zeros(len(p), int); i = np.arange(views) + .5; z = 1 - 2 * i / views; a = np.pi * (1 + 5 ** .5) * i; D = np.c_[np.sqrt(1 - z * z) * np.cos(a), z, np.sqrt(1 - z * z) * np.sin(a)]
    lo = np.min([q.min(0) for q, _ in pts] + [p.min(0)], 0); c = (lo + np.max([q.max(0) for q, _ in pts] + [p.max(0)], 0)) / 2; R = np.linalg.norm(c - lo) + 2 * pixel; w = int(2 * R / pixel) + 3
    def view(d):
        k = np.flatnonzero((seen < (1 if ever_hidden else 2)) & (n @ d > .15))
        if not len(k): return k
        u = unit(np.cross(d, [0, 1, 0] if abs(d[1]) < .9 else [1, 0, 0])); v = np.cross(d, u); M = np.stack([u, v], 1); at = lambda x: (lambda g: g[:, 0] * w + g[:, 1])(((x - c) @ M + R) / pixel // 1).astype(np.int64); hidden = np.zeros(len(k), bool); q = at(p[k]); depth = p[k] @ d; needed = np.zeros(w * w, bool); needed[q] = True
        for x, gap in pts: r = at(x); m = np.flatnonzero(needed[r]); z = np.full(w * w, -np.inf); np.maximum.at(z, r[m], x[m] @ d); hidden |= z[q] > depth + gap       # only the pixels where one of the points falls
        return k[hidden if ever_hidden else ~hidden]
    for g in blocks(len(D), 4):       # four views at a time; those already seen twice are left out of the next ones
        _pause()
        for k in _run.map(view, D[g]): seen[k] += 1
    return seen > (0 if ever_hidden else 1)
