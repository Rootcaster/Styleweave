"""Minimal read-only SqPack reader (index2 lookup, standard/texture/model entries)."""
import struct, zlib, os
ROOT = ''
CAT = {'common': '00', 'bgcommon': '01', 'bg': '02', 'cut': '03', 'chara': '04', 'shader': '05', 'ui': '06', 'sound': '07', 'vfx': '08', 'exd': '0a', 'game_script': '0b', 'music': '0c'}

def h(path): return (~zlib.crc32(path.lower().encode())) & 0xffffffff

_idx = {}; _syn = {}
def _load_index(cat):
    if cat in _idx: return _idx[cat]
    p = ROOT + cat + '0000.win32.index2'
    with open(p, 'rb') as f: b = f.read()
    hs = struct.unpack_from('<I', b, 0x0c)[0]
    off, size = struct.unpack_from('<II', b, hs + 8)
    soff, ssize = struct.unpack_from('<II', b, hs + 0x54)
    _idx[cat] = d = {hh: data for hh, data in struct.iter_unpack('<II', memoryview(b)[off:off + (size & ~7)])}
    _syn[cat] = {b[soff + i + 16:soff + i + 256].split(b'\0', 1)[0].decode('latin1').lower(): struct.unpack_from('<I', b, soff + i + 8)[0] for i in range(0, ssize & ~255, 256)} if ssize else {}
    return d

def _block(f, pos):
    f.seek(pos)
    hsz, _, csz, usz = struct.unpack('<IIII', f.read(16))
    if csz == 32000:
        return f.read(usz)
    return zlib.decompress(f.read(csz), -15)

def read(path):
    cat = CAT.get(path.split('/')[0].lower())
    if not cat: return None
    d = _load_index(cat)
    data = d.get(h(path))
    if data is not None and (data & 1): data = _syn[cat].get(path.lower())
    if data is None: return None
    datid = (data >> 1) & 7; off = (data & ~0xF) * 8
    with open(ROOT + f'{cat}0000.win32.dat{datid}', 'rb') as f:
        f.seek(off)
        hsz, typ, usz = struct.unpack('<III', f.read(12))
        f.seek(off)
        head = f.read(hsz)
        if typ == 2:
            n = struct.unpack_from('<I', head, 20)[0]
            out = b''
            for i in range(n):
                bo, cs, us = struct.unpack_from('<IHH', head, 24 + i * 8)
                out += _block(f, off + hsz + bo)
            return out
        if typ == 4:
            nmip = struct.unpack_from('<I', head, 20)[0]
            mips = [struct.unpack_from('<5I', head, 24 + i * 20) for i in range(nmip)]
            tbl = 24 + nmip * 20
            f.seek(off + hsz); texhdr = f.read(mips[0][0])
            out = texhdr
            for co, cs, ds, bo, bc in mips:
                pos = off + hsz + co
                for k in range(bc):
                    sz = struct.unpack_from('<H', head, tbl + (bo + k) * 2)[0]
                    out += _block(f, pos); pos += sz
            return out
        if typ == 3:
            v = struct.unpack_from('<6I', head, 0)
            q = 24
            usz11 = struct.unpack_from('<11I', head, q); q += 44
            csz11 = struct.unpack_from('<11I', head, q); q += 44
            off11 = struct.unpack_from('<11I', head, q); q += 44
            bidx = struct.unpack_from('<11H', head, q); q += 22
            bcnt = struct.unpack_from('<11H', head, q); q += 22
            nmesh, nmat, nlod, ibs, eg, _ = struct.unpack_from('<HHBBBB', head, q); q += 8
            tblpos = q
            def sect(i):
                if bcnt[i] == 0: return b''
                pos = off + hsz + off11[i]; out = b''
                for k in range(bcnt[i]):
                    sz = struct.unpack_from('<H', head, tblpos + (bidx[i] + k) * 2)[0]
                    out += _block(f, pos); pos += sz
                return out
            stack = sect(0); runtime = sect(1)
            vbuf = [sect(2 + i) for i in range(3)]
            ebuf = [sect(5 + i) for i in range(3)]
            ibuf = [sect(8 + i) for i in range(3)]
            body = stack + runtime
            voff = [0] * 3; ioff = [0] * 3; vsz = [0] * 3; isz = [0] * 3
            cur = 0x44 + len(body)
            data_ = b''
            for i in range(3):
                voff[i] = cur; vsz[i] = len(vbuf[i]); data_ += vbuf[i]; cur += len(vbuf[i])
                data_ += ebuf[i]; cur += len(ebuf[i])
                ioff[i] = cur; isz[i] = len(ibuf[i]); data_ += ibuf[i]; cur += len(ibuf[i])
            hdr = struct.pack('<IIIHH3I3I3I3IBBBB', v[5], len(stack), len(runtime), nmesh, nmat,
                              *voff, *ioff, *vsz, *isz, nlod, ibs, eg, 0)
            return hdr + body + data_
        raise ValueError(f'type {typ}')
