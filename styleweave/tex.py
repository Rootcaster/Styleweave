"""Textures of the game: RGBA array -> .tex, compressed (BC7) with its smaller versions."""
import struct
from concurrent.futures import ThreadPoolExecutor
import numpy as np


W4 = np.array([0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64])
NEAR = np.abs(np.arange(1025)[:, None] / 16 - W4).argmin(1)       # place of each sixteenth between the two colours
def _bc7(a):
    """RGBA array whose sides are multiples of 4 -> BC7 blocks (mode 6: two colours per block and 14 between them)."""
    h, w = a.shape[:2]; every = a.reshape(h // 4, 4, w // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4).astype('f4')
    def ends(e):       # 7 bits per channel and a last bit shared by the four
        q = np.stack([np.clip(np.floor((e - p) / 2 + .5), 0, 127) * 2 + p for p in (0, 1)]); k = ((q - e) ** 2).sum(-1).argmin(0); return np.take_along_axis(q, k[None, :, :, None], 0)[0]
    def fit(b, q):
        u = (q[:, 1] - q[:, 0]).astype('f4'); x = b - q[:, None, 0]; i = NEAR[np.clip(np.einsum('nka,na->nk', x, u) * (1024 / np.maximum((u * u).sum(1), 1e-3))[:, None] + .5, 0, 1024).astype('i4')]; x -= (W4[i] / 64).astype('f4')[..., None] * u[:, None]; return i, np.einsum('nka,nka->n', x, x)
    def pack(b):
        m = b.mean(1, keepdims=True); x = b - m; v = np.linalg.eigh(np.einsum('nka,nkb->nab', x, x))[1][..., -1]; t = np.einsum('nka,na->nk', x, v); q = ends(np.clip(np.stack([m[:, 0] + t.min(1)[:, None] * v, m[:, 0] + t.max(1)[:, None] * v], 1), 0, 255)); i, err = fit(b, q)
        for _ in range(2):       # best two colours for these places, then best places for these colours
            s = W4[i] / 64; r = 1 - s; aa, bb, ab = (r * r).sum(1), (s * s).sum(1), (r * s).sum(1); det = aa * bb - ab * ab; ok = det > 1e-3; det = np.where(ok, det, 1)[:, None]; ra, sb = np.einsum('nk,nkc->nc', r, b), np.einsum('nk,nkc->nc', s, b)
            n = ends(np.clip(np.stack([(ra * bb[:, None] - sb * ab[:, None]) / det, (sb * aa[:, None] - ra * ab[:, None]) / det], 1), 0, 255)); j, new = fit(b, n); better = ok & (new < err); q[better], i[better], err[better] = n[better], j[better], new[better]
        turn = i[:, 0] > 7; q[turn] = q[turn][:, ::-1]; i[turn] = 15 - i[turn]; q = q.astype(np.uint64); i = i.astype(np.uint64); lo = np.full(len(b), 64, np.uint64); at = 7       # the first place is written on 3 bits
        for c in range(4):
            for e in (0, 1): lo |= (q[:, e, c] >> np.uint64(1)) << np.uint64(at); at += 7
        lo |= (q[:, 0, 0] & np.uint64(1)) << np.uint64(63); hi = (q[:, 1, 0] & np.uint64(1)) | i[:, 0] << np.uint64(1)
        for k in range(1, 16): hi |= i[:, k] << np.uint64(4 * k)
        return np.stack([lo, hi], 1).astype('<u8').tobytes()
    with ThreadPoolExecutor(4) as t: return b''.join(t.map(pack, np.array_split(every, max(len(every) // 4096, 1))))


def tex(a, border=False, light=True):
    """RGBA array -> .tex with its smaller versions. border: the edge stays transparent in every version. light: compressed, four times smaller."""
    a = np.asarray(a, 'u1'); h, w = a.shape[:2]; levels = []; b = a.astype('f4')
    while True:
        c = np.clip(b + .5, 0, 255).astype('u1')
        if border and len(levels): c[[0, -1]] = 0; c[:, [0, -1]] = 0
        levels.append(_bc7(c) if light else c[..., [2, 1, 0, 3]].tobytes()); y, x = b.shape[:2]
        if min(x, y) <= 4 or len(levels) == 13: break
        b = b.reshape(y // 2, 2, x // 2, 2, 4).mean((1, 3))
    d = bytearray(80); struct.pack_into('<IIHHHH', d, 0, 0x00800000, 0x6432 if light else 0x1450, w, h, 1, len(levels)); struct.pack_into('<3I', d, 16, 0, 1, 2); o = 80
    for i, l in enumerate(levels): struct.pack_into('<I', d, 28 + 4 * i, o); o += len(l)
    return bytes(d) + b''.join(levels)
