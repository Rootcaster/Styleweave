"""Animations of the game, read from the installation of the user and played on an outfit. Nothing of the game is shipped with the program.

A .pap holds Havok animations: for every frame, the place of each bone relative to its parent. Points follow their bones as in the game, with the weights of the model. What the game computes on top (cloth, hair and breast physics) is not reproduced."""
import re, struct, threading
import numpy as np
from . import hktag, sqpack
RATE = 30.       # frames per second
MOVES = [       # name shown, file of the game, animation in this file
    ('Standing', 'resident/idle', 'cbnm_id0'), ('Walking', 'resident/move_a', 'cbnm_01f_lp0'), ('Running', 'resident/move_a', 'cbnm_02f_lp0'), ('Sprinting', 'resident/move_a', 'cbnm_sprint_lp0'),
    ('Sitting on a chair', 'emote/sit', 'cbem_sit'), ('Sitting on the ground', 'emote/jmn', 'cbem_jmn'), ('Kneeling', 'emote/kneel', 'cbem_kneel'), ('Kneeling, head down', 'emote/dogeza', 'cbem_dogeza'), ('Lying down', 'emote/loop_emot07_loop', None),
    ('Bowing', 'emote/bow', 'cbem_bow'), ('Stretching', 'emote/stretch', 'cbem_stretch'), ('Arms up', 'emote/cheer', 'cbem_cheer'), ('Squats', 'emote/loop_emot10_loop', None), ('Sit-ups', 'emote/loop_emot09_loop', None), ('Push-ups', 'emote/loop_emot08_loop', None), ('Dancing', 'emote/dance', 'cbem_dance')]


# ---------- compressed animation (cubic curves, block after block)
def _packed(kind, b):
    """Rotations stored on 32, 40, 48 or 128 bits: n x 4."""
    if kind == 5: return np.frombuffer(b, '<f4').reshape(-1, 4).astype(float)
    if kind == 1:
        a = np.frombuffer(b, 'u1').reshape(-1, 5).astype(np.int64); v = (a << np.arange(0, 40, 8)).sum(1); c = np.stack([(v >> s & 0xfff) for s in (0, 12, 24)], 1); c = (c - 2047) / 2895; miss = v >> 36 & 3; minus = v >> 38 & 1
    elif kind == 2:
        d = np.frombuffer(b, '<u2').reshape(-1, 3).astype(np.int64); c = ((d & 0x7fff) - 16383) / 23169; miss = d[:, 1] >> 15 << 1 | d[:, 0] >> 15; minus = d[:, 2] >> 15
    elif kind == 0:
        v = np.frombuffer(b, '<u4').astype(np.int64); low = (v & 0x3ffff).astype(float); w = 1 - ((v >> 18 & 0x3ff) / 1023) ** 2; a = np.floor(np.sqrt(low)); f = np.where(a > 0, (low - a * a) / np.maximum(2 * a, 1), 0) * np.pi / 2; t = a / 511 * np.pi / 2; k = np.sqrt(np.maximum(1 - w * w, 0))
        r = np.stack([np.sin(t) * np.cos(f) * k, np.sin(t) * np.sin(f) * k, np.cos(t) * k, w], 1); return np.where(v[:, None] >> np.arange(28, 32) & 1, -r, r)
    else: raise ValueError(f'rotation {kind}')
    last = np.sqrt(np.maximum(1 - (c * c).sum(1), 0)) * np.where(minus, -1, 1); r = np.empty((len(c), 4)); n = np.arange(len(c)); others = np.array([[1, 2, 3], [0, 2, 3], [0, 1, 3], [0, 1, 2]])[miss]; r[n[:, None], others] = c; r[n, miss] = last; return r


SIZE = {0: 4, 1: 5, 2: 6, 5: 16}; STEP = {0: 4, 1: 1, 2: 2, 5: 4}
def _curve(n, p, U, frames):
    """Share of each control point at each frame."""
    M = np.zeros((len(frames), n + 1))
    for row, u in enumerate(frames):
        s = n if u >= U[n + 1] else p
        while s < n and not U[s] <= u < U[s + 1]: s += 1
        N = [1.] + [0.] * p
        for j in range(1, p + 1):
            kept = 0.
            for r in range(j): a, b = U[s + r + 1] - u, u - U[s + 1 - j + r]; t = N[r] / (a + b) if a + b else 0.; N[r] = kept + a * t; kept = b * t
            N[j] = kept
        M[row, s - p:s + 1] = N
    return M


def _spline(a):
    """(moves, rotations, scales) of a compressed animation: frames x tracks."""
    nt, nf, most = a['numberOfTransformTracks'], a['numFrames'], a['maxFramesPerBlock']; data = bytes(a['data']); T = np.zeros((nf, nt, 3)); S = np.ones((nf, nt, 3)); R = np.zeros((nf, nt, 4)); R[..., 3] = 1
    for b, start in enumerate(a['blockOffsets']):
        f0 = b * (most - 1); f1 = min(nf - 1, f0 + most - 1); frames = range(f1 - f0 + 1); at = slice(f0, f1 + 1); base = p = start + a['maskAndQuantizationSize']
        align = lambda p, k: p + (base - p) % k
        def knots(p): n = struct.unpack_from('<H', data, p)[0]; d = data[p + 2]; e = p + 3 + n + d + 2; return n, _curve(n, d, data[p + 3:e], frames), e
        for t in range(nt):
            kinds, *masks = data[start + 4 * t:start + 4 * t + 4]
            for to, mask, kind in ((T, masks[0], kinds & 3), (R, masks[1], kinds >> 2 & 15), (S, masks[2], kinds >> 6 & 3)):
                if to is R:
                    if mask & 0xf0: n, M, p = knots(p); p = align(p, STEP[kind]); e = p + SIZE[kind] * (n + 1); R[at, t] = M @ _packed(kind, data[p:e]); p = e
                    elif mask: p = align(p, STEP[kind]); R[at, t] = _packed(kind, data[p:p + SIZE[kind]])[0]; p += SIZE[kind]
                elif mask:
                    moving = [i for i in range(3) if mask >> i & 16]
                    if moving: n, M, p = knots(p)
                    p = align(p, 4); ends = []
                    for i in range(3):
                        if mask >> i & 1: to[at, t, i] = struct.unpack_from('<f', data, p)[0]; p += 4
                        elif i in moving: ends.append(struct.unpack_from('<2f', data, p)); p += 8
                    if moving: wide = kind == 1; p = align(p, 2); q = np.frombuffer(data, '<u2' if wide else 'u1', (n + 1) * len(moving), p).reshape(n + 1, -1); p += q.nbytes; lo, hi = np.array(ends).T; to[f0:f1 + 1, t, moving] = M @ (q / (65535 if wide else 255) * (hi - lo) + lo)
                p = align(p, 4)
    return T, R / np.linalg.norm(R, axis=-1, keepdims=True), S


# ---------- files
def _file(race, name): return sqpack.read(f'chara/human/{race}/animation/a0001/bt_common/{name}.pap')
def _tracks(raw, name):
    """(bones, moves, rotations, scales, frames per second) of an animation of a .pap, the first one if name is None."""
    n = struct.unpack_from('<H', raw, 8)[0]; info, hk, end = struct.unpack_from('<3I', raw, 14); found = {raw[i:i + 32].split(b'\0')[0].decode(): struct.unpack_from('<H', raw, i + 34)[0] for i in range(info, info + 40 * n, 40)}
    k = next(iter(found.values())) if name is None else found[name]; f = hktag.parse(raw[hk:end]); c = f.find('hkaAnimationContainer')[0]; a, b = f.deref(c['animations'][k]), f.deref(c['bindings'][k])
    if a.type.name == 'hkaSplineCompressedAnimation': T, R, S = _spline(a); rate = 1 / a['frameDuration']
    elif a.type.name == 'hkaInterleavedUncompressedAnimation': r = np.array(a['transforms'], float).reshape(-1, a['numberOfTransformTracks'], 12); T, R, S = r[..., :3], r[..., 4:8], r[..., 8:11]; rate = (len(r) - 1) / a['duration'] if a['duration'] else RATE
    else: raise ValueError(a.type.name)
    return list(b['transformTrackToBoneIndices']) or list(range(T.shape[1])), T, R, S, rate


def _turns(R):
    x, y, z, w = np.moveaxis(R, -1, 0); return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(R.shape[:-1] + (3, 3))


class Skeleton:
    """The bones of a race at rest, as the models are drawn."""
    known = {}
    @classmethod
    def of(c, race):
        if race not in c.known: c.known[race] = c(race)
        return c.known[race]
    def __init__(self, race):
        b = sqpack.read(f'chara/human/{race}/skeleton/base/b0001/skl_{race}b0001.sklb')
        if b is None: raise FileNotFoundError(race)
        s = hktag.parse(b[struct.unpack_from('<I', b, 12)[0] if b[4:8] != b'0021' else struct.unpack_from('<H', b, 10)[0]:]).find('hkaSkeleton')[0]; r = np.array(s['referencePose'], float)
        self.clip_lock = threading.Lock()
        self.race = race; self.names = [x['name'] for x in s['bones']]; self.index = {n: i for i, n in enumerate(self.names)}; self.parents = list(s['parentIndices']); self.T, self.R, self.S = r[:, :3], r[:, 4:8], r[:, 8:11]; self.rest = self.world(self.T[None], self.R[None], self.S[None])[0]; self.back = np.linalg.inv(self.rest); self.clips = {}
    def world(self, T, R, S):
        """Place of every bone in the model, as Havok does it: the size of a bone is passed on to its children, but does not move them."""
        A = _turns(R); T = np.array(T, float); S = np.array(S, float)
        for i, p in enumerate(self.parents):
            if p >= 0: T[:, i] = T[:, p] + np.einsum('nij,nj->ni', A[:, p], T[:, i]); A[:, i] = A[:, p] @ A[:, i]; S[:, i] *= S[:, p]
        M = np.zeros(T.shape[:2] + (4, 4)); M[..., 3, 3] = 1; M[..., :3, 3] = T; M[..., :3, :3] = A * S[..., None, :]; return M

    def _placed(self, W, rate):
        """away: move that keeps the middle of the body where it is at rest, so that someone sitting on the ground stays in the picture."""
        l = [i for i, n in enumerate(self.names) if n.startswith(('j_kao', 'j_asi', 'j_te', 'j_kosi'))]; middle = lambda P: (P[..., l, :].min(-2) + P[..., l, :].max(-2)) / 2; away = middle(self.rest[None, :, :3, 3])[0] - middle(W[..., :3, 3]).mean(0)
        return (W @ self.back)[..., :3, :].astype('f4'), rate, away.astype('f4')

    def play(self, name, animation):
        with self.clip_lock:
            return self._load_clip(name, animation)

    def _load_clip(self, name, animation):
        """(where every bone takes the points of the model, for each frame: frames x bones x 3 x 4; frames per second; move that keeps the body in the picture). Kept: the next time is immediate."""
        if (name, animation) not in self.clips:
            race = next((r for r in (self.race, *(['c1101'] if self.race[1:3] in ('11', '12') else ['c0101'] if int(self.race[1:3]) % 2 else ['c0201', 'c0101'])) if (raw := _file(r, name))), None)       # as in the game: a race without an animation of its own borrows it from the Hyur women, then from the men; the Lalafell women from the men
            if race is None: raise FileNotFoundError(name)
            bones, t, r, s, rate = _tracks(raw, animation); other = race != self.race and Skeleton.of(race); T, R, S = (np.repeat(x[None], len(t), 0) for x in (self.T, self.R, self.S))
            if other:       # same rotations; the lengths stay those of this race, and what moves the body is in proportion to its height
                l = [(k, self.index[other.names[b]], b) for k, b in enumerate(bones) if other.names[b] in self.index]; k, i, b = map(list, zip(*l)); tall = self.rest[self.index['j_kosi'], 1, 3] / other.rest[other.index['j_kosi'], 1, 3]; R[:, i], S[:, i] = r[:, k], s[:, k]; T[:, i] += (t[:, k] - other.T[b]) * tall
            else: T[:, bones], R[:, bones], S[:, bones] = t, r, s
            self.clips[name, animation] = self._placed(self.world(T, R, S), rate)
        return self.clips[name, animation]


# ---------- points that follow the bones
LIKE = [('asi_(e|oya|hito|naka|kusu|ko)(_|$)', 'j_asi_e'), ('asi_d', 'j_asi_d'), ('asi_c|sune', 'j_asi_c'), ('asi_|daitai|hiza', 'j_asi_a'), ('hito', 'j_hito_b'), ('naka', 'j_naka_b'), ('kusu', 'j_kusu_b'), ('oya', 'j_oya_b'), ('_ko(_|$)', 'j_ko_b'), ('mune', 'j_mune'), ('nitou|ude_a', 'j_ude_a'), ('ude', 'j_ude_b'), ('te(_|$)', 'j_te'), ('sako', 'j_sako'), ('fukubu|heso', 'j_sebo_a'), ('shiri|kosi|sao|kin|ana', 'j_kosi')]
def carrier(bone, W, names, skeleton):
    """Bone of the game that carries a bone which the game does not know: added by a body, or belonging to a garment."""
    if bone.startswith(('iv_', 'ya_', 'j_', 'n_')):
        side = bone[-2:] if bone[-2:] in ('_l', '_r') else ''
        for pattern, b in LIKE:
            if re.search(pattern, bone) and (b + side in skeleton.index or b in skeleton.index): return b + side if b + side in skeleton.index else b
    w = W[:, names.index(bone)]; best = max((n for n in names if n in skeleton.index), key=lambda n: float(w @ W[:, names.index(n)]), default=None)       # the one with which it shares the most points
    return best if best and w @ W[:, names.index(best)] > 0 else 'j_kosi'


class Moving:
    """A mesh that follows the bones."""
    def __init__(self, P, N, names, W, skeleton):
        self.P, self.N = np.c_[P, np.ones(len(P))].astype('f4'), np.asarray(N, 'f4'); names = list(names); W = np.asarray(W, float); W = W / np.maximum(W.sum(1, keepdims=True), 1e-9); r = {}
        for k in np.flatnonzero(W.any(0)): b = names[k] if names[k] in skeleton.index else carrier(names[k], W, names, skeleton); r[b] = r.get(b, 0) + W[:, k]
        r = r or {'j_kosi': np.ones(len(P))}; self.bones = [skeleton.index[b] for b in r]; self.W = np.stack(list(r.values()), 1).astype('f4')
    def at(self, M):
        """Points and normals for the bones of one frame."""
        m = (self.W @ M[self.bones].reshape(-1, 12)).reshape(-1, 3, 4); N = np.einsum('nij,nj->ni', m[..., :3], self.N); return np.einsum('nij,nj->ni', m, self.P), N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
