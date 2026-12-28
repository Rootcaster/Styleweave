"""Makeup of a mod (the skin textures of a face), given to other faces, races and genders.

Every face of the game is drawn on the same plan, one half mirrored on the other: a picture made for one fits all of them. Two exceptions: the plan of the Au Ra fills half of a square texture, the one of the Hrothgar is their own."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import numpy as np
from PIL import Image, ImageFilter
from . import geo, races, sqpack, tex, textures
KINDS = dict(base=textures.DIFFUSE, norm=textures.NORMAL, mask=textures.MASK); HROTHGAR = '1501', '1601'; AU_RA = '1301', '1401'
plan = lambda r: 'hrothgar' if r in HROTHGAR else 'au ra' if r in AU_RA else 'common'


@lru_cache(None)
def paths(r, f):
    """{kind: path of the texture that this face really uses}: many faces share those of another."""
    maps = textures.material(sqpack.read(f'chara/human/c{r}/obj/face/f{f:04}/material/mt_c{r}f{f:04}_fac_a.mtrl'))[2]; r = {}
    for p in maps.values():
        for k in KINDS:
            if p.lower().endswith(f'_{k}.tex'): r[k] = p.lower()
    return r


@lru_cache(None)
def _skin(r, f):
    skin, _ = races.face(r, f); names = sorted({o for m in skin for o in m.bones}); return np.concatenate([m.P for m in skin]), np.concatenate([m.UV for m in skin]), np.concatenate([m.weights(names) for m in skin]), names, np.concatenate([m.tris + k for m, k in zip(skin, np.cumsum([0] + [m.vc for m in skin]))])


MARKS = [((a, b), (c, d)) for a, b, c, d in (       # the same points of the face on the common plan and on the one of the Hrothgar
    (.195, .392, .291, .389), (.405, .387, .392, .453), (.30, .377, .343, .413), (.30, .395, .330, .445), (.30, .365, .357, .403), (.30, .410, .322, .462),       # eye: corners, edges, around
    (.150, .345, .220, .360), (.280, .315, .310, .340), (.400, .330, .390, .370),       # eyebrow
    (.012, .390, .020, .360), (.012, .500, .005, .430), (.063, .533, .070, .455), (.100, .535, .105, .460),       # nose
    (.235, .635, .153, .637), (.012, .615, .010, .606), (.012, .635, .010, .625), (.012, .672, .010, .665),       # mouth
    (.012, .760, .020, .740), (.012, .280, .070, .320), (.012, .200, .150, .250), (.400, .550, .420, .580), (.450, .780, .380, .730), (.550, .380, .550, .380))]       # chin, forehead, cheek, jaw, temple


def _warp(a, b):
    """Smooth change of place that sends points a on points b (thin plate, slightly loose)."""
    phi = lambda d: np.where(d > 0, d * d * np.log(np.maximum(d, 1e-9)), 0); n = len(a); K = phi(np.linalg.norm(a[:, None] - a[None], axis=2)) + np.eye(n) * 1e-4; Q = np.c_[np.ones(n), a]; A = np.block([[K, Q], [Q.T, np.zeros((3, 3))]]); c = np.linalg.solve(A, np.r_[b, np.zeros((3, 2))])
    return lambda x: np.concatenate([phi(np.linalg.norm(p[:, None] - a[None], axis=2)) @ c[:n] + np.c_[np.ones(len(p)), p] @ c[n:] for p in np.array_split(x, len(x) // 20000 + 1)])


@lru_cache(None)
def where(ra, fa, rb, fb, n=256):
    """For each place of the texture of face b (n x n over its whole surface), the place of the texture of face a that shows the same point of the face. -9: none."""
    pa, pb = plan(ra), plan(rb); y, x = (np.mgrid[0:n, 0:n] + .5) / n; u = np.stack([x, y], -1).reshape(-1, 2); half = np.array([.5, 1.])
    common = u / half if pb == 'au ra' else u
    if (pa == 'hrothgar') != (pb == 'hrothgar'): x, y = np.array(MARKS).transpose(1, 0, 2); common = _warp(y, x)(u) if pb == 'hrothgar' else _warp(x, y)(common)
    r = common * half if pa == 'au ra' else common
    if pa == 'au ra': r[r[:, 0] > .5] = -9
    if pb == 'au ra': r[u[:, 0] > .5] = -9
    r[(r < 0).any(1) | (r > 1).any(1)] = -9; return r.reshape(n, n, 2)


@lru_cache(None)
def region(r, f, n=256):
    """1 where the texture is the skin of the head: not the teeth, the ears, the scales on their own nor the piercings."""
    P, U, W, names, T = _skin(r, f); w = geo.weld_vertices(np.c_[U, np.zeros(len(U))], 1e-4); t = w[T]; piece = geo.pieces(w.max() + 1, t.T.ravel(), np.roll(t, 1, 1).T.ravel())[w]; keep = np.zeros(len(U), bool); nose = [i for i, o in enumerate(names) if o in ('j_f_hana', 'j_f_hana_l', 'j_f_dhana', 'j_f_uhana', 'j_f_hoho_l', 'j_f_shoho_l')]
    main = np.bincount(piece, W[:, nose].sum(1) if nose else np.ones(len(U))).argmax(); keep = piece == main; im = np.zeros((n, n), 'f4'); Q = U[T[keep[T].all(1)]]; Q = geo.scatter(np.concatenate([Q, np.zeros((*Q.shape[:2], 1))], 2), .5 / n); i = np.clip((Q[:, :2] * n).astype(int), 0, n - 1); im[i[:, 1], i[:, 0]] = 1
    return np.asarray(Image.fromarray((im * 255).astype('u1')).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.2)), 'f4') / 255


def size(a, w, h): return a if a.shape[:2] == (h, w) else np.dstack([np.asarray(Image.fromarray(a[..., c].astype('f4')).resize((w, h), Image.BICUBIC if w * h >= a.shape[0] * a.shape[1] else Image.BOX)) for c in range(a.shape[2])])
def look(a, at):
    """Values of picture a at the places at (.., 2)."""
    h, w = a.shape[:2]; x, y = np.clip(at[..., 0] * w - .5, 0, w - 1.001), np.clip(at[..., 1] * h - .5, 0, h - 1.001); i, j = y.astype(int), x.astype(int); v, u = (y - i)[..., None], (x - j)[..., None]
    return a[i, j] * (1 - u) * (1 - v) + a[i, j + 1] * u * (1 - v) + a[i + 1, j] * (1 - u) * v + a[i + 1, j + 1] * u * v
def _soft(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def _around(a):
    """Colour of the skin around each point."""
    s = [np.asarray(Image.fromarray(np.clip(a[..., c], 0, 255).astype('u1')).resize((64, 64), Image.BOX).filter(ImageFilter.MedianFilter(15)), 'f4') for c in range(a.shape[2])]; return size(np.dstack(s), a.shape[1], a.shape[0])


def fine(at, w, h, rows):
    """Rows of the map at (n x n x 2) enlarged to w x h. Where the map jumps from one piece of the texture to another, each side is continued on its own."""
    n = at.shape[0]; gx, gy = np.diff(at, axis=1, append=at[:, -1:]), np.diff(at, axis=0, append=at[-1:]); far = lambda g: np.abs(g).max(2) > .02; bx, by = np.roll(gx, 1, 1), np.roll(gy, 1, 0); gx = np.where(far(gx)[..., None], np.where(far(bx)[..., None], 0, bx), gx); gy = np.where(far(gy)[..., None], np.where(far(by)[..., None], 0, by), gy)
    y, x = np.meshgrid((np.arange(rows.start, rows.stop) + .5) * n / h - .5, (np.arange(w) + .5) * n / w - .5, indexing='ij'); y, x = y.astype('f4'), x.astype('f4'); i, j = np.clip(np.floor(y + .5), 0, n - 1).astype(int), np.clip(np.floor(x + .5), 0, n - 1).astype(int); return at[i, j] + gx[i, j] * (x - j)[..., None] + gy[i, j] * (y - i)[..., None]


def _turned(c, t): x, y = c[..., 0] - 127.5, c[..., 1] - 127.5; return np.dstack([t[..., 0] * x + t[..., 1] * y + 127.5, t[..., 2] * x + t[..., 3] * y + 127.5, c[..., 2:]])


KNOWN = 4.       # below: the bare skin on which a texture was drawn was found
def _box(a, n): return np.dstack([np.asarray(Image.fromarray(a[..., c].astype('f4')).resize((n, n), Image.BOX)) for c in range(a.shape[2])])
def settle(new, old, zone=None):
    """old, with the general look of new: for a skin that is not known, what differs everywhere is the skin, not the drawing. zone: where something is drawn (n x n), when another texture tells it."""
    N, O = size(new.astype('f4'), 256, 256), size(old.astype('f4'), 256, 256); d = N - O
    if zone is None: shift = np.dstack([np.asarray(Image.fromarray(np.clip(_box(d, 64)[..., c] / 2 + 127.5, 0, 255).astype('u1')).filter(ImageFilter.MedianFilter(15)), 'f4') * 2 - 255 for c in range(4)])
    else:
        w = 1 - size(zone[..., None], 256, 256); many = _box(w, 16); usual = np.median(d[w[..., 0] > .5], 0) if (w > .5).any() else np.zeros(4); shift = np.where(many > .15, _box(d * w, 16) / np.maximum(many, 1e-3), usual)
    return np.clip(old + size(shift, old.shape[1], old.shape[0]), 0, 255)
def drawn(new, old):
    """Where new differs from old, a little enlarged (256 x 256, 0 to 1)."""
    s = _soft(np.abs(size(new.astype('f4'), 256, 256) - size(old.astype('f4'), 256, 256))[..., :3].max(2) / 255, .06, .22); return np.asarray(Image.fromarray((s * 255).astype('u1')).filter(ImageFilter.MaxFilter(5)), 'f4') / 255


def carry(new, old, own, at, inside, whole=False, strength=1., turn=None, only=None):
    """new: texture of the mod; old: the skin without makeup that it replaces; own: texture of the new face or body; at, inside: where() and region(). RGBA arrays. whole: all the skin of the mod, not only what was drawn on it. turn: for a relief, how its directions change at each place (n x n x 4). only: where something may be drawn (n x n, on the plan of new), for a skin that is not known: elsewhere the new face or body keeps exactly its own."""
    h = max(new.shape[0], own.shape[0]); w = h * own.shape[1] // own.shape[0]; out = np.empty((h, w, 4), 'u1'); small = lambda a: size(a, 512, 512) if a.shape[0] > 512 or a.shape[1] > 512 else a.astype('f4')
    def clean():
        N, O = size(small(new), 512, 512), size(small(old), 512, 512); return (_soft(np.abs(O - _around(O))[..., :3].max(2), 8, 20) * (1 - _soft(np.abs(N - _around(N))[..., :3].max(2), 6, 14)))[..., None]       # a mark of the first face that the mod erased is not makeup
    cleaned = None if whole else clean()
    new, old, own, at, inside = (np.asarray(a, 'f4') for a in (new, old, own, at, inside)); cleaned = None if whole else cleaned.astype('f4'); turn = None if turn is None else turn.astype('f4')
    def band(y):
        rows = range(y, min(y + 128, h)); A = fine(at, w, h, rows); ok = (A[..., :1] > -1); A = np.clip(A, 0, 1); G = np.stack(np.meshgrid((np.arange(w) + .5) / w, (np.array(rows) + .5) / h), -1).astype('f4'); base = look(own, G); take = lambda t: _turned(look(t, A), look(turn, G)) if turn is not None else look(t, A); m = take(new)
        if whole: r = m
        else: d = m - take(old); c = 1 - look(cleaned, A); s = c * _soft(np.abs(d[..., :3]).max(2) / 255, .06, .22)[..., None]; s = s if only is None else s * look(only[..., None], A); r = m * s + (1 - s) * (base + d * c if only is None else base)
        out[rows.start:rows.stop] = np.clip(base + (r - base) * look(inside[..., None], G) * ok * strength + .5, 0, 255)
    with ThreadPoolExecutor(4) as p: list(p.map(band, range(0, h, 128)))
    return out


# ---------- faces with a model of their own
def asymmetric(raw, r, f):
    """raw: model that a mod gives to a face. True when each side has its own half of the texture."""
    ms = _fac(raw); P, U = np.concatenate([m.P for m in ms]), np.concatenate([m.UV for m in ms]); return bool((P[:, 0] > .01).any() and (P[:, 0] < -.01).any() and abs(U[P[:, 0] > .01, 0].mean() - U[P[:, 0] < -.01, 0].mean()) > .2)
def _fac(raw):
    from . import mdl
    return [m for m in mdl.read(raw)[0] if m.vc and '_fac_a' in m.mat]


def unfold(raw, r, f, side=1, n=512):
    """For each place of the usual plan of face f, the place of the texture of the mod that shows the same point of one side of the face (1: left, -1: right). The model of the mod has the same points, laid out differently."""
    from .skin import spread
    ms = _fac(raw); usual = races.face(r, f)[0]; key = lambda P: [tuple(x) for x in np.round(P * 20000).astype(int)]; known = {}
    for m in ms:
        k = key(m.P)
        for t in m.tris: known.setdefault(frozenset(k[i] for i in t), {k[i]: m.UV[i] for i in t})
    at = np.full((n, n, 2), -9., 'f4')
    for m in usual:
        k = key(m.P); ok = m.P[m.tris].mean(1)[:, 0] * side > 0
        for t in m.tris[ok]:
            q = known.get(frozenset(k[i] for i in t))
            if q is None: continue
            A, B, C = (np.mod(m.UV[t], 1.0000001) * n); lo, hi = np.floor(np.minimum(np.minimum(A, B), C)).astype(int), np.ceil(np.maximum(np.maximum(A, B), C)).astype(int); y, x = np.mgrid[max(lo[1], 0):min(hi[1] + 1, n), max(lo[0], 0):min(hi[0] + 1, n)]; X, Y = x + .5 - A[0], y + .5 - A[1]; u, v = B - A, C - A; D = u[0] * v[1] - u[1] * v[0]
            if abs(D) < 1e-9: continue
            s, z = (X * v[1] - Y * v[0]) / D, (u[0] * Y - u[1] * X) / D; i = (s >= -.02) & (z >= -.02) & (s + z <= 1.02); a, b, c = (q[k[j]] for j in t); at[y[i], x[i]] = a + (b - a) * s[i][:, None] + (c - a) * z[i][:, None]
    return spread(at.astype(float), at[..., 0] > -5)[0].astype('f4')


def flat(new, at, kind, like):
    """Texture of the mod laid out on the usual plan of the face. like: (height, width) of a texture on this plan."""
    from .skin import turns
    h = new.shape[0]; w = h * like[1] // like[0]; A = fine(at, w, h, range(h)); r = look(new, np.clip(A, 0, 1))
    if kind == 'norm': G = np.stack(np.meshgrid((np.arange(w) + .5) / w, (np.arange(h) + .5) / h), -1); r = _turned(r, look(turns(at), G))
    return np.clip(r + .5, 0, 255).astype('u1')


def convert(new, ra, fa, rb, fb, kind='base', whole=False, strength=1., limit=4096):
    """new: content of the texture of the mod for face (ra, fa), or an RGBA array on its usual plan. Returns the RGBA array for face (rb, fb)."""
    old, own = (textures.decode(sqpack.read(paths(*x)[kind])) for x in ((ra, fa), (rb, fb))); old, own = np.asarray(old), np.asarray(own); new = np.asarray(textures.decode(new, limit)) if isinstance(new, bytes) else new; only = None
    if kind == 'mask' and not whole and np.median(np.abs(size(new.astype('f4'), 256, 256) - size(old.astype('f4'), 256, 256))[..., :3].max(2)) > KNOWN: old = settle(new, old); only = np.ones((8, 8), 'f4')       # another skin than the one of the game: only its drawing is taken, not the way it shines
    at = where(ra, fa, rb, fb); r = carry(new, old, own, at, region(rb, fb) * look(region(ra, fa)[..., None], np.clip(at, 0, 1))[..., 0], whole, strength, None, only)
    if kind == 'norm': r[..., 3] = np.clip(size(own, r.shape[1], r.shape[0])[..., 3], 0, 255)       # not a colour: what the game keeps there stays
    return r
