"""What makes a hairstyle move: its own bones (.sklb) and how they swing (.phyb). A hairstyle finds them by the number of its skeleton, which may differ from one race to the other. Here: which ones a hairstyle uses, in the game or in a mod, and the same ones placed on another race."""
import re, struct
from functools import lru_cache
import numpy as np
from . import hktag, races, sqpack
def folder(r, s): return f'chara/human/c{r}/skeleton/hair/h{s:04}/'
def bones_file(r, s): return f'{folder(r, s)}skl_c{r}h{s:04}.sklb'
def swing_file(r, s): return f'{folder(r, s)}phy_c{r}h{s:04}.phyb'


# ---------- bones
def _recent(b): return b[6:8] == b'31'
def _start(b): return struct.unpack_from('<I', b, 12)[0] if _recent(b) else struct.unpack_from('<H', b, 10)[0]
def _tree(b): t = hktag.parse(b[_start(b):]); return t, t.find('hkaSkeleton')[0]
def _turn(q): x, y, z, w = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
def _quaternion(m):
    k = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0], [m[1, 0] + m[0, 1], m[1, 1] - m[0, 0] - m[2, 2], 0, 0], [m[2, 0] + m[0, 2], m[2, 1] + m[1, 2], m[2, 2] - m[0, 0] - m[1, 1], 0], [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], np.trace(m)]]) / 3; w, v = np.linalg.eigh(k); q = v[:, -1]; return q if q[3] >= 0 else -q
def _whole(up, pose):
    """Place of each bone on the character."""
    M = []
    for p, r in zip(up, pose): m = np.eye(4); m[:3, :3] = _turn(r[4:8]) * np.asarray(r[8:11]); m[:3, 3] = r[:3]; M.append(M[p] @ m if p >= 0 else m)
    return M
@lru_cache(64)
def names(b):
    try: return frozenset(o['name'] for o in _tree(b)[1]['bones'])
    except (AssertionError, IndexError, KeyError, ValueError, struct.error): return frozenset()       # a damaged file: as if it had no bones
@lru_cache(None)
def _head(r):
    """Place of the head of a race in the skeletons of its hairstyles."""
    for s in sorted({s for (x, _), s in races.hair_skeletons().items() if x == r}):
        if b := sqpack.read(bones_file(r, s)):
            _, k = _tree(b); l = [o['name'] for o in k['bones']]
            if 'j_kao' in l and k['parentIndices'][l.index('j_kao')] < 0: return list(k['referencePose'][l.index('j_kao')])


def place(b, a, r, down=lambda P: P):
    """The bones of race a, on race r: they go where the strands go. down: what is done to the length of the strands."""
    t, k = _tree(b); l = [o['name'] for o in k['bones']]; up = list(k['parentIndices']); old = _whole(up, k['referencePose']); D = races.matrix('j_kao', a, r); u, _, v = np.linalg.svd(D[:3, :3]); R = u @ v; head = _head(r); new = []
    for i, p in enumerate(up):
        if p < 0:       # held by the body
            if l[i] == 'j_kao' and head: k['referencePose'][i] = list(head)
            m = np.eye(4); q = k['referencePose'][i]; m[:3, :3] = _turn(q[4:8]); m[:3, 3] = q[:3]; new.append(m); continue
        m = np.eye(4); m[:3, :3] = R @ _turn(_quaternion(old[i][:3, :3])); m[:3, 3] = down((D @ old[i])[None, :3, 3])[0]; new.append(m); n = np.linalg.inv(new[p]) @ m; row = list(k['referencePose'][i]); row[:3] = n[:3, 3].tolist(); row[4:8] = _quaternion(n[:3, :3]).tolist(); k['referencePose'][i] = row
    h = bytearray(b[:_start(b)]); struct.pack_into('<I', h, 20 if _recent(b) else 12, int(r)); return bytes(h) + hktag.serialize(t)


# ---------- how they swing
def _text(b, p): return re.split(rb'[\0\xfe]', b[p:p + 32], maxsplit=1)[0].decode('latin-1')
def _sizes(b):
    """[(place in the file, bone that it is measured from)] for every length. Angles, forces and speeds are the same for every race."""
    at, sim = struct.unpack_from('<II', b, 8); r = []
    if at != sim:
        n = b[at:at + 5]; p = at + 8
        for _ in range(n[0]): x, y = _text(b, p + 32), _text(b, p + 64); r += [(p + 96 + 4 * i, x) for i in range(3)] + [(p + 108 + 4 * i, y) for i in range(3)] + [(p + 120, x)]; p += 124
        for _ in range(n[1]): r += [(p + 64 + 4 * i, _text(b, p + 32)) for i in range(13)]; p += 116
        for _ in range(n[2]): x = _text(b, p + 32); r += [(p + 64 + 4 * i, x) for i in (0, 1, 2, 6)]; p += 92
        for _ in range(n[3]): r += [(p + 128 + 4 * i, _text(b, p + 32)) for i in (0, 1, 2, 9)]; p += 168
        for _ in range(n[4]): r += [(p + 64 + 4 * i, _text(b, p + 32)) for i in range(4)]; p += 80
    if sim < len(b):
        for i in range(struct.unpack_from('<I', b, sim)[0]):
            h = sim + 4 + 72 * i; count = b[h:h + 8]; start = lambda k: sim + 4 + struct.unpack_from('<I', b, h + 40 + 4 * k)[0]
            for c in range(count[2]):
                p = start(2) + 48 * c; nodes = struct.unpack_from('<H', b, p + 2)[0]; q = sim + 4 + struct.unpack_from('<I', b, p + 44)[0]; r += [(p + 24 + 4 * j, 'j_kao') for j in range(3)] + [(q + 84 * j + 32, 'j_kao') for j in range(nodes)]
            for c in range(count[3]): r.append((start(3) + 32 * c + 8, 'j_kao'))
            for k, size in ((4, 52), (5, 48)):
                for c in range(count[k]): p = start(k) + size * c; r += [(p + 32 + 4 * j, _text(b, p)) for j in range(3)]
    return r
def resize(b, a, r):
    b = bytearray(b)
    if len(b) < 16 or b[:4] == bytes(4): return bytes(b)
    for p, bone in _sizes(b): D = races.matrix(bone if races.known_bone(bone) else 'j_kao', a, r)[:3, :3]; v, = struct.unpack_from('<f', b, p); struct.pack_into('<f', b, p, v * abs(np.linalg.det(D)) ** (1 / 3))
    return bytes(b)


# ---------- which ones
class Skeletons:
    """Skeletons that a hairstyle finds when an option of a mod is chosen: those of this option, else of the mod, else of the game."""
    def __init__(self, mod=None, option=None):
        self.f, self.est, self.read = {}, {}, mod.read if mod else None
        if not mod: return
        norm = lambda k: k.replace('\\', '/').lower(); l = [o for _, o in mod.options() if o is not option]
        for o in ([option] if option else []) + l:
            for k, v in (o.get('Files') or {}).items():
                if '/skeleton/hair/' in norm(k) and (n := mod.names.get(norm(v))): self.f.setdefault(norm(k), n)
            for x in o.get('Manipulations') or []:
                q = x.get('Manipulation') or {}
                if x.get('Type') == 'Est' and q.get('Slot') == 'Hair': self.est.setdefault((q.get('Gender'), q.get('Race'), q.get('SetId')), q.get('Entry'))
    def key(self): return tuple(sorted(self.f.items())), tuple(sorted(self.est.items(), key=str))
    def number(self, r, h): return self.est.get((*races.for_penumbra(r).values(), h), races.hair_skeletons().get((r, h)))
    def own(self, r, s): return bool({bones_file(r, s), swing_file(r, s)} & set(self.f))
    def file(self, k):
        try: return self.read(self.f[k]) if k in self.f else sqpack.read(k)
        except (OSError, ValueError, struct.error): return None
    def fits(self, r, s, bones): return s is not None and bool(b := self.file(bones_file(r, s))) and bones <= names(b)


def find(s, bones, a, b, h, n, down=lambda P: P):
    """Skeleton for hairstyle n of race b, made from hairstyle h of race a. s: Skeletons. Returns (its number, files to add to the pack), or None when nothing knows these bones."""
    bones = set(bones); tries = [x for x in dict.fromkeys([s.number(a, h), *sorted(int(o[6:10]) for o in bones if re.match(r'j_ex_h\d{4}_', o))]) if x is not None]; source = next((x for x in tries if s.fits(a, x, bones)), None)
    if source is not None and s.own(a, source):       # made by the author of the mod: the movement is the one of the mod
        if a == b or s.own(b, source) and s.fits(b, source, bones): return source, {}
        return source, _given(s, a, b, source, down)
    for x in dict.fromkeys([races.hair_skeletons().get((b, n)), *tries]):
        if s.fits(b, x, bones): return x, {}
    return None if source is None else (source, _given(s, a, b, source, down))
def _given(s, a, b, x, down):
    r = {bones_file(b, x): place(s.file(bones_file(a, x)), a, b, down)}
    if p := s.file(swing_file(a, x)): r[swing_file(b, x)] = resize(p, a, b)
    return r
