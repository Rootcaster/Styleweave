"""General FFXIV .mdl reader/writer (LOD0 only, single-LOD output in the layout Penumbra/TexTools exports use).
Mesh keeps raw vertex streams + declaration, so untouched attributes pass through bit-exact."""
import struct, numpy as np
from . import own
TS = {1: 8, 2: 12, 3: 16, 5: 4, 8: 4, 13: 4, 14: 8, 17: 8}
MESH = '<HHIHHHHI3I3BB'; LOD = '<2H2f8H8I'; MH = '<f9H2BH2B2f2H4B'
STD_DECL = [(0, 0, 2, 0, 0), (0, 12, 8, 1, 0), (0, 16, 5, 2, 0), (1, 0, 2, 3, 0), (1, 12, 8, 6, 0), (1, 16, 8, 7, 0), (1, 20, 3, 4, 0), (1, 36, 1, 4, 1)]
STD_STRD = [20, 44]

class Mesh:
    def __init__(self, mat, decl, strd, streams, vc, tris, bones, subs):
        self.mat = mat; self.decl = list(decl); self.strd = list(strd); self.streams = [bytearray(x) for x in streams]; self.vc = vc
        self.tris = np.asarray(tris, np.int64).reshape(-1, 3); self.bones = list(bones); self.subs = list(subs); self.keys = []; self.base = np.zeros(0, int); self.delta = np.zeros((0, 3))
    def copy(self):
        r = Mesh(self.mat, self.decl, self.strd, self.streams, self.vc, self.tris.copy(), self.bones, self.subs); r.keys, r.base, r.delta = list(self.keys), self.base.copy(), self.delta.copy(); return r
    # Shape keys: the game replaces some corners of the triangles by spare vertices, to flatten a sleeve below a long glove or trousers below boots.
    # keys: [(name, corners (positions in tris.ravel()), number of the spare vertex for each)]. A spare vertex is a vertex of the mesh (base) moved by delta: it follows whatever happens to that vertex.
    def with_spares(self):
        """The mesh as stored in the file, spare vertices at the end."""
        n = self.vc + len(self.base); r = Mesh(self.mat, self.decl, self.strd, [bytes(s) + np.frombuffer(bytes(s), np.uint8).reshape(self.vc, w)[self.base].tobytes() for s, w in zip(self.streams, self.strd)], n, self.tris, self.bones, self.subs); r.keys = self.keys; r.spares_at = self.vc
        if len(self.base): P = r.P.copy(); P[self.vc:] += self.delta; r.set(0, P)
        return r
    def _take_spares(self, keys):
        """keys: [(name, corners, vertices that replace them)], as read. The spare vertices leave the mesh."""
        used = np.zeros(self.vc, bool); used[self.tris.ravel()] = True; keys = [(n, c[k], v[k]) for n, c, v in keys if (k := ~used[v]).any()]
        if keys:
            c, v = np.concatenate([k[1] for k in keys]), np.concatenate([k[2] for k in keys]); spare, first, back = np.unique(v, return_index=True, return_inverse=True); self.base = self.tris.ravel()[c[first]]; self.delta = self.P[spare] - self.P[self.base]; at = np.cumsum([0] + [len(k[1]) for k in keys]); self.keys = [(k[0], k[1], back.ravel()[a:b]) for k, a, b in zip(keys, at, at[1:])]
        return self if used.all() else compact(self)
    def el(self, usage, ui=0):
        r = [e for e in self.decl if e[3] == usage and e[4] == ui]
        return r[0] if r else None
    def _view(self, e):
        st, o, t = e[0], e[1], e[2]
        a = np.frombuffer(self.streams[st], np.uint8).reshape(self.vc, self.strd[st])
        return a[:, o:o + TS[t]], t
    def get(self, usage, ui=0):
        e = self.el(usage, ui)
        if e is None: return None
        v, t = self._view(e); v = np.ascontiguousarray(v)
        if t in (1, 2, 3): return v.view('<f4').astype(np.float64)
        if t in (13, 14): return v.view('<f2').astype(np.float64)
        if t == 8: return v.astype(np.float64) / 255
        if t in (5, 17): return v.astype(np.float64)
    def set(self, usage, arr, ui=0):
        e = self.el(usage, ui); st, o, t = e[0], e[1], e[2]
        a = np.frombuffer(self.streams[st], np.uint8).reshape(self.vc, self.strd[st]).copy()
        n = TS[t]; arr = np.asarray(arr, np.float64)
        if t in (1, 2, 3):
            k = n // 4; old = a[:, o:o + n].copy().view('<f4'); new = old.copy(); c = min(k, arr.shape[1]); new[:, :c] = arr[:, :c]
            a[:, o:o + n] = new.astype('<f4').view(np.uint8).reshape(self.vc, n)
        elif t in (13, 14):
            k = n // 2; old = a[:, o:o + n].copy().view('<f2'); new = old.copy(); c = min(k, arr.shape[1]); new[:, :c] = arr[:, :c]
            a[:, o:o + n] = new.astype('<f2').view(np.uint8).reshape(self.vc, n)
        elif t == 8: a[:, o:o + arr.shape[1]] = np.clip(np.floor(arr * 255 + 0.5), 0, 255).astype(np.uint8)
        else: a[:, o:o + arr.shape[1]] = arr.astype(np.uint8)
        self.streams[st] = bytearray(a.tobytes())
    P = property(lambda s: s.get(0)[:, :3])
    N = property(lambda s: s.get(3)[:, :3])
    UV = property(lambda s: s.get(4)[:, :2])
    def weights(self, names=None):
        """dense (vc, len(names)) weights; names defaults to the mesh bone list"""
        names = self.bones if names is None else names; idx = {n: i for i, n in enumerate(names)}
        we = self.el(1); ie = self.el(2); wv, wt = self._view(we); iv, it = self._view(ie)
        w = wv.astype(np.float64); i = iv.astype(np.int64)
        if wt == 8 or wt == 5 or wt == 17: w = w / 255
        out = np.zeros((self.vc, len(names)))
        remap = np.array([idx.get(b, -1) for b in self.bones] + [-1] * 256)
        for k in range(w.shape[1]):
            j = remap[i[:, k]]; ok = (w[:, k] > 0) & (j >= 0)
            np.add.at(out, (np.nonzero(ok)[0], j[ok]), w[ok, k])
        return out
    def set_weights(self, names, W, most_bones=64):
        """Replace the bones and weights (dense, one column per name), within the number of influences this mesh can store."""
        we, ie = self.el(1), self.el(2); n = min(TS[we[2]], TS[ie[2]], len(names)); W = np.asarray(W, float); s = np.argsort(-W.sum(0))[:most_bones]; s = np.sort(s[W[:, s].sum(0) > 0]); W = W[:, s]; n = min(n, len(s))
        o = np.argsort(-W, axis=1, kind='stable')[:, :n]; w = np.take_along_axis(W, o, 1); w = w / np.maximum(w.sum(1, keepdims=True), 1e-12); q = np.floor(w * 255 + .5).astype(np.int64); q[:, 0] += 255 - q.sum(1); a, b = np.zeros((self.vc, TS[we[2]])), np.zeros((self.vc, TS[ie[2]])); a[:, :n] = q; b[:, :n] = np.where(q > 0, o, 0)
        self.set(1, a / 255 if we[2] == 8 else a); self.set(2, b / 255 if ie[2] == 8 else b); self.bones = [names[i] for i in s]
    def keep_tris(self, mask):
        """drop triangles (mask False), fixing sub-mesh ranges"""
        mask = np.asarray(mask, bool); cum = np.concatenate([[0], np.cumsum(mask)])
        self.subs = [(int(cum[a]), int(cum[a + n] - cum[a]), at) for a, n, at in self.subs]; self.tris = self.tris[mask]
        self.keys = [(name, 3 * cum[c[k] // 3] + c[k] % 3, v[k]) for name, c, v in self.keys if (k := mask[c // 3]).any()]

def _strings(b, p):
    nstr, _, ssz = struct.unpack_from('<HHI', b, p); sp = p + 8; strs = bytes(b[sp:sp + ssz])
    return strs, sp + ssz
def read(b):
    b = bytes(b); ver, stack, runtime, ndecl, nmat = struct.unpack_from('<IIIHH', b, 0)
    decls = []
    for i in range(ndecl):
        els = []
        for j in range(17):
            s, o, t, u, ui = struct.unpack_from('<5B', b, 0x44 + i * 136 + j * 8)
            if s == 255: break
            els.append((s, o, t, u, ui))
        decls.append(els)
    strs, p = _strings(b, 0x44 + ndecl * 136); name = lambda o: strs[o:strs.index(b'\0', o)].decode()
    mh = struct.unpack_from(MH, b, p)
    meshc, attrc, subc, matc, bonec, btc, shpc, shmc, shvc = mh[1:10]; elc = mh[12]; tsmc = mh[13]; f2 = mh[14]; tssc = mh[18]
    q = p + 56 + elc * 32; lod = struct.unpack_from(LOD, b, q); q += 180 + (120 if f2 & 0x10 else 0)
    meshes = [struct.unpack_from(MESH, b, q + 36 * i) for i in range(meshc)]; q += 36 * meshc
    attrs = [name(o) for o in struct.unpack_from(f'<{attrc}I', b, q)]; q += 4 * attrc + 20 * tsmc
    subs = [struct.unpack_from('<IIIHH', b, q + 16 * i) for i in range(subc)]; q += 16 * subc + 10 * tssc
    mats = [name(o) for o in struct.unpack_from(f'<{matc}I', b, q)]; q += 4 * matc
    bones = [name(o) for o in struct.unpack_from(f'<{bonec}I', b, q)]; q += 4 * bonec
    tabs = []
    if ver >= 0x1000006:
        for t in range(btc):
            off, cnt = struct.unpack_from('<HH', b, q + 4 * t); tabs.append([bones[j] for j in struct.unpack_from(f'<{cnt}H', b, q + 4 * t + off * 4)])
    else:
        for t in range(btc):
            cnt = struct.unpack_from('<I', b, q + 132 * t + 128)[0]; tabs.append([bones[j] for j in struct.unpack_from(f'<{cnt}H', b, q + 132 * t)])
    q += 4 * btc + 2 * struct.unpack_from('<H', b, p + 44)[0] if ver >= 0x1000006 else 132 * btc; shapes = [struct.unpack_from('<I6H', b, q + 16 * i) for i in range(shpc)]; q += 16 * shpc; shape_meshes = [struct.unpack_from('<3I', b, q + 12 * i) for i in range(shmc)]; values = np.frombuffer(b, '<u2', 2 * shvc, q + 12 * shmc).reshape(-1, 2).astype(np.int64); keys = {}
    for o, first, _, _, n, _, _ in shapes:
        for start, count, at in shape_meshes[first:first + n]: keys.setdefault(start, []).append((name(o), values[at:at + count, 0], values[at:at + count, 1]))
    end = 0x44 + stack + runtime; bb = {n: bytes(b[end - (bonec - i) * 32: end - (bonec - i) * 32 + 32]) for i, n in enumerate(bones)}
    head = struct.unpack_from('<6I', b, 16); vdo, ido = (head[0], head[3]) if head[0] and head[3] else (lod[18], lod[19]); out = []       # as the game does: some tools moved the data without correcting the second address, the one of the level of detail
    for mi in range(lod[0], lod[0] + lod[1]):
        m = meshes[mi]; vc = m[0]; ic = m[2]; start = m[7]; nst = max(e[0] for e in decls[mi]) + 1
        streams = [b[vdo + m[8 + k]: vdo + m[8 + k] + vc * m[11 + k]] for k in range(nst)]
        tris = np.frombuffer(b[ido + start * 2: ido + (start + ic) * 2], '<u2').reshape(-1, 3)
        sl = []
        for k in range(m[4], m[4] + m[5]):
            so, sc, mask = subs[k][:3]; sl.append(((so - start) // 3, sc // 3, [attrs[i] for i in range(32) if mask >> i & 1 and i < len(attrs)]))
        out.append(Mesh(mats[m[3]], decls[mi], m[11:11 + nst], streams, vc, tris, tabs[m[6]] if m[6] < len(tabs) else [], sl))
        if own.SHAPE_KEYS and start in keys and vc: out[-1] = out[-1]._take_spares([(n, c, v) for n, c, v in keys[start] if len(c) and c.max() < ic and v.max() < vc])
    return out, dict(bonebb=bb, radius=mh[0], bones=bones, attrs=attrs)

def write(meshes, bonebb={}):
    meshes = [m.with_spares() for m in meshes if m.vc]
    if not meshes: raise ValueError('Empty model')
    attrs = []; bones = []; mats = []; keys = list(dict.fromkeys(k[0] for m in meshes for k in m.keys)); values = b''; found = {k: [] for k in keys}
    for m in meshes:
        for _, _, at in m.subs:
            for a in at:
                if a not in attrs: attrs.append(a)
        for bn in m.bones:
            if bn not in bones: bones.append(bn)
        if m.mat not in mats: mats.append(m.mat)
    sb = b''; off = {}
    for n in attrs + bones + mats + keys:
        off[n] = len(sb); sb += n.encode() + b'\0'
    nstr = len(attrs) + len(bones) + len(mats) + len(keys); sb += b'\0' * ((-len(sb)) % 4 or 4)
    # buffers
    vb = b''; ib = b''; mrec = []; srec = []; sbm = []; sbs = 0
    for mi, m in enumerate(meshes):
        vbo = [0, 0, 0]
        for k, st in enumerate(m.streams):
            assert len(st) == m.vc * m.strd[k]; vbo[k] = len(vb); vb += bytes(st)
        start = len(ib) // 2; ic = m.tris.size; assert m.vc < 65536 and (m.tris.max() < m.vc if ic else True)
        ib += m.tris.astype('<u2').tobytes(); ib += b'\0' * ((-len(ib)) % 16)
        subs = m.subs if m.subs else [(0, len(m.tris), [])]; s0 = len(srec)
        for a, n, at in subs:
            mask = sum(1 << attrs.index(x) for x in at)
            srec.append((start + a * 3, n * 3, mask, sbs, len(m.bones))); sbs += len(m.bones)
        sbm += list(range(len(m.bones)))
        strd = list(m.strd) + [0] * (3 - len(m.strd))
        mrec.append((m.vc, 0, ic, mats.index(m.mat), s0, len(subs), mi, start, *vbo, *strd, len(m.streams)))
        for k, c, v in m.keys: found[k].append((start, len(c), len(values) // 4)); values += np.stack([c, v + m.spares_at], 1).astype('<u2').tobytes()
    allp = np.concatenate([m.P for m in meshes]); mn, mx = allp.min(0), allp.max(0); radius = float(np.linalg.norm(np.maximum(np.abs(mn), np.abs(mx))))
    rt = struct.pack('<HHI', nstr, 0, len(sb)) + sb
    rt += struct.pack(MH, radius, len(meshes), len(attrs), len(srec), len(mats), len(bones), len(meshes), len(keys), sum(map(len, found.values())), len(values) // 4, 1, 4, 0, 0, 0, 0.0, 0.0, 0, 0, 0, 0, 0, 0)
    # total of the bone tables, 4-byte padding included: the game derives the following addresses from it (too small a total = crash on load)
    rt += struct.pack('<HHH6x', sum(len(m.bones) + len(m.bones) % 2 for m in meshes), 0, 0)
    lodpos = len(rt); rt += b'\0' * 180
    for r in mrec: rt += struct.pack(MESH, *r)
    rt += b''.join(struct.pack('<I', off[a]) for a in attrs)
    for r in srec: rt += struct.pack('<IIIHH', *r)
    rt += b''.join(struct.pack('<I', off[a]) for a in mats) + b''.join(struct.pack('<I', off[a]) for a in bones)
    # bone tables (v6): headers then data, offsets in u32 units relative to each header
    nt = len(meshes); data = b''; hdr = b''
    for t, m in enumerate(meshes):
        pos = 4 * nt + len(data); hdr += struct.pack('<HH', (pos - 4 * t) // 4, len(m.bones))
        data += struct.pack(f'<{len(m.bones)}H', *[bones.index(x) for x in m.bones]); data += b'\0' * ((-len(data)) % 4)
    rt += hdr + data; at = 0
    for k in keys: rt += struct.pack('<I6H', off[k], at, 0, 0, len(found[k]), 0, 0); at += len(found[k])
    rt += b''.join(struct.pack('<3I', *x) for k in keys for x in found[k]) + values
    rt += struct.pack('<I', len(sbm) * 2) + struct.pack(f'<{len(sbm)}H', *sbm)
    ndecl = len(meshes); cur = 0x44 + ndecl * 136 + len(rt) + 1; pad = (-cur) % 8
    rt += bytes([pad]) + b'\0' * pad
    rt += struct.pack('<8f', mn[0], min(mn[1], 0.0), mn[2], 1, mx[0], mx[1], mx[2], 1) + struct.pack('<8f', mn[0], mn[1], mn[2], 1, mx[0], mx[1], mx[2], 1) + b'\0' * 64
    dflt = next(iter(bonebb.values())) if bonebb else b'\0' * 32
    for bn in bones: rt += bonebb.get(bn, dflt)
    vdo = 0x44 + ndecl * 136 + len(rt); ido = vdo + len(vb); end = ido + len(ib)
    rt = bytearray(rt)
    struct.pack_into(LOD, rt, lodpos, 0, len(meshes), 0.0, 100.0, len(meshes), 0, len(meshes), 0, 0, 0, len(meshes), 0, 0, ido, 0, 0, len(vb), len(ib), vdo, ido)
    head = struct.pack('<IIIHH', 0x1000006, ndecl * 136, len(rt), ndecl, len(mats)) + struct.pack('<3I', vdo, end, end) + struct.pack('<3I', ido, end, end)
    head += struct.pack('<3I', len(vb), 0, 0) + struct.pack('<3I', len(ib), 0, 0) + bytes([1, 1, 0, 0])
    dc = b''
    for m in meshes:
        d = b''.join(struct.pack('<5B3x', *e) for e in m.decl); d += struct.pack('<5B3x', 255, 0, 0, 0, 0); d += b'\0' * (136 - len(d)); dc += d
    return head + dc + bytes(rt) + vb + ib

def vnormals(P, T, weld=True):
    P = np.asarray(P, float); n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    if weld:
        key = np.round(P * 20000).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
    else: inv = np.arange(len(P))
    acc = np.zeros((inv.max() + 1, 3))
    for k in range(3): np.add.at(acc, inv[T[:, k]], n)
    N = acc[inv]; return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

def tangents(P, N, UV, T):
    """per-vertex bitangent (dP/dv) + handedness, as stored by the game in usage 6"""
    p0, p1, p2 = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]; u0, u1, u2 = UV[T[:, 0]], UV[T[:, 1]], UV[T[:, 2]]
    e1, e2 = p1 - p0, p2 - p0; d1, d2 = u1 - u0, u2 - u0; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-14, 1e-14, det)
    tan = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None]; bit = -(e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None]
    Ta = np.zeros_like(P); Ba = np.zeros_like(P)
    for k in range(3): np.add.at(Ta, T[:, k], tan); np.add.at(Ba, T[:, k], bit)
    Ta -= N * (Ta * N).sum(1, keepdims=True); Ta /= np.maximum(np.linalg.norm(Ta, axis=1, keepdims=True), 1e-12)
    Bo = np.cross(N, Ta); h = np.where((Bo * Ba).sum(1) >= 0, 1.0, -1.0); Bn = Bo * h[:, None]
    return Bn, h

def new_mesh(mat, P, tris, UV, bones, W, N=None, COLUMNS=None, subs=None, hand_flip=False):
    P = np.asarray(P, float); n = len(P); tris = np.asarray(tris, np.int64).reshape(-1, 3); UV = np.asarray(UV, float)
    if N is None: N = vnormals(P, tris)
    B, h = tangents(P, N, UV, tris)
    W = np.asarray(W, float); order = np.argsort(-W, axis=1)[:, :4]; w = np.take_along_axis(W, order, 1); w = w / np.maximum(w.sum(1, keepdims=True), 1e-12)
    if w.shape[1] < 4: w = np.pad(w, ((0, 0), (0, 4 - w.shape[1]))); order = np.pad(order, ((0, 0), (0, 4 - order.shape[1])))
    q = np.floor(w * 255 + 0.5).astype(np.int64); q[:, 0] += 255 - q.sum(1); idx = np.where(q > 0, order, 0)
    s0 = np.zeros((n, 20), np.uint8); s0[:, :12] = P.astype('<f4').view(np.uint8).reshape(n, 12); s0[:, 12:16] = q; s0[:, 16:20] = idx
    s1 = np.zeros((n, 44), np.uint8); s1[:, :12] = N.astype('<f4').view(np.uint8).reshape(n, 12)
    s1[:, 12:15] = np.clip(np.floor((B * 0.5 + 0.5) * 255 + 0.5), 0, 255); hh = (h < 0) if not hand_flip else (h > 0); s1[:, 15] = np.where(hh, 0, 255)
    s1[:, 16:20] = 255 if COLUMNS is None else np.clip(np.asarray(COLUMNS) * 255 + 0.5, 0, 255)
    uv4 = np.zeros((n, 4)); uv4[:, :2] = UV; s1[:, 20:36] = uv4.astype('<f4').view(np.uint8).reshape(n, 16)
    return Mesh(mat, STD_DECL, STD_STRD, [s0.tobytes(), s1.tobytes()], n, tris, bones, subs or [(0, len(tris), [])])

def compact(m):
    """drop vertices no triangle uses"""
    used = np.zeros(m.vc, bool); used[m.tris.ravel()] = True; remap = np.cumsum(used) - 1
    streams = [np.frombuffer(bytes(st), np.uint8).reshape(m.vc, m.strd[k])[used].tobytes() for k, st in enumerate(m.streams)]
    r = Mesh(m.mat, m.decl, m.strd, streams, int(used.sum()), remap[m.tris], m.bones, m.subs)
    if m.keys: keep = np.unique(np.concatenate([v for *_, v in m.keys])); keep = keep[used[m.base[keep]]]; new = np.full(len(m.base), -1); new[keep] = np.arange(len(keep)); r.base, r.delta = remap[m.base[keep]], m.delta[keep]; r.keys = [(n, c[k], new[v[k]]) for n, c, v in m.keys if (k := new[v] >= 0).any()]
    return r
