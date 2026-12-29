"""TexTools packs (.ttmp, .ttmp2) and installed Penumbra mod folders, read as Penumbra packs."""
from io import BytesIO
import json, os, struct, zipfile, zlib
from pathlib import Path
ARCHIVES = '.pmp', '.zip', '.ttmp2', '.ttmp'


class Folder:
    """A mod installed in Penumbra, read like an archive."""
    def __init__(self, f): self.f = Path(f); self.names = [str(p.relative_to(self.f)).replace(os.sep, '/') for p in self.f.rglob('*') if p.is_file()]
    def namelist(self): return self.names
    def open(self, n): return open(self.f / n, 'rb')
    def read(self, n): return (self.f / n).read_bytes()
    def close(self): pass
    def __enter__(self): return self
    def __exit__(self, *a): pass


def is_ttmp(z): names = set(z.namelist()); return 'TTMPL.mpl' in names and 'TTMPD.mpd' in names
def pack_members(z):
    norm = lambda n: n.replace('\\', '/').lower()
    return [n for n in z.namelist() if norm(n).endswith(('.pmp', '.ttmp2', '.ttmp')) and '__macosx' not in norm(n).split('/') and not norm(n).split('/')[-1].startswith('._')]


def open_archive(f):
    """Open a folder, a BytesIO, a .pmp, a .zip or a .ttmp/.ttmp2 as a ZipFile-like reader."""
    if isinstance(f, (str, os.PathLike)) and Path(f).is_dir(): return Folder(f)
    z = zipfile.ZipFile(f)
    if is_ttmp(z):
        with z: return unpack(z)
    return z


def open_member(z, name):
    """Open a nested .pmp or .ttmp/.ttmp2 inside a .zip."""
    inner = zipfile.ZipFile(BytesIO(z.read(name)))
    if is_ttmp(inner):
        with inner: return unpack(inner)
    return inner


def packs_inside(f):
    """Packs in an archive or folder, without unpacking models. [None]: the path is itself a pack."""
    p = Path(f)
    if p.is_dir(): return [None] if (p / 'meta.json').is_file() else []
    with zipfile.ZipFile(p) as z:
        names = {n.replace('\\', '/').lower() for n in z.namelist()}
        return [None] if 'meta.json' in names or is_ttmp(z) else pack_members(z)


def _block(b, pos):
    hsz, _, csz, usz = struct.unpack_from('<IIII', b, pos)
    if hsz < 16 or usz > 65536: raise ValueError('TTMP block')
    start = pos + hsz
    raw = b[start:start + usz] if csz == 32000 else zlib.decompressobj(-15).decompress(b[start:start + csz], usz + 1)
    if len(raw) != usz: raise ValueError('TTMP block size')
    return raw


def entry(b, off):
    hsz, typ, usz = struct.unpack_from('<III', b, off); head = b[off:off + hsz]
    if typ == 2:
        n = struct.unpack_from('<I', head, 20)[0]
        return b''.join(_block(b, off + hsz + struct.unpack_from('<IHH', head, 24 + i * 8)[0]) for i in range(n))[:usz]
    if typ == 4:
        nmip = struct.unpack_from('<I', head, 20)[0]; mips = [struct.unpack_from('<5I', head, 24 + i * 20) for i in range(nmip)]
        tbl = 24 + nmip * 20; out = b[off + hsz:off + hsz + mips[0][0]]
        for co, cs, ds, bo, bc in mips:
            pos = off + hsz + co
            for k in range(bc): out += _block(b, pos); pos += struct.unpack_from('<H', head, tbl + (bo + k) * 2)[0]
        return out
    if typ == 3:
        v = struct.unpack_from('<6I', head, 0); q = 24 + 88
        off11 = struct.unpack_from('<11I', head, q); q += 44
        bidx = struct.unpack_from('<11H', head, q); q += 22
        bcnt = struct.unpack_from('<11H', head, q); q += 22
        nmesh, nmat, nlod, ibs, eg, _ = struct.unpack_from('<HHBBBB', head, q); q += 8
        def sect(i):
            pos = off + hsz + off11[i]; out = b''
            for k in range(bcnt[i]): out += _block(b, pos); pos += struct.unpack_from('<H', head, q + (bidx[i] + k) * 2)[0]
            return out
        stack = sect(0); runtime = sect(1); vb = [sect(2 + i) for i in range(3)]; eb = [sect(5 + i) for i in range(3)]; ib = [sect(8 + i) for i in range(3)]
        voff = [0] * 3; ioff = [0] * 3; cur = 0x44 + len(stack) + len(runtime); data = b''
        for i in range(3): voff[i] = cur; data += vb[i] + eb[i]; cur += len(vb[i]) + len(eb[i]); ioff[i] = cur; data += ib[i]; cur += len(ib[i])
        hdr = struct.pack('<IIIHH3I3I3I3IBBBB', v[5], len(stack), len(runtime), nmesh, nmat, *voff, *ioff, *[len(x) for x in vb], *[len(x) for x in ib], nlod, ibs, eg, 0)
        return hdr + stack + runtime + data
    raise ValueError(typ)


def unpack(z):
    """Map TexTools v1 (.ttmp) or v2 (.ttmp2) pages to in-memory Penumbra options. Never extract game paths to disk."""
    if z.getinfo('TTMPL.mpl').file_size > 16 * 1024**2: raise ValueError('TTMPL > 16 MiB')
    raw_mpl = z.read('TTMPL.mpl').decode('utf-8-sig')
    try: data = json.loads(raw_mpl)
    except json.JSONDecodeError: data = dict(SimpleModsList=[json.loads(l) for l in raw_mpl.splitlines() if l.strip()])
    if z.getinfo('TTMPD.mpd').file_size > 512 * 1024**2: raise ValueError('TTMPD > 512 MiB')
    blob = z.read('TTMPD.mpd'); output = BytesIO(); seen = {}

    def option(name, mods):
        files = {}
        for mod in mods or []:
            key = (mod.get('FullPath') or '').replace(chr(92), '/').lower()
            if not key.startswith('chara/') or '..' in key.split('/') or key.endswith('.meta'): continue
            offset = mod['ModOffset']
            if offset not in seen:
                size = mod['ModSize']
                if offset < 0 or size <= 0 or offset + size > len(blob): raise ValueError('TTMP offset')
                raw = entry(memoryview(blob)[offset:offset + size].tobytes(), 0)
                if output.tell() + len(raw) > 768 * 1024**2: raise ValueError('TTMP > 768 MiB')
                seen[offset] = f'textools/{offset}.' + key.split('.')[-1]
                dest.writestr(seen[offset], raw)
            files[key] = seen[offset]
        return dict(Name=name, Files=files)

    with zipfile.ZipFile(output, 'w') as dest:
        groups = []
        for page in data.get('ModPackPages') or []:
            for group in page.get('ModGroups') or []:
                options = group.get('OptionList') or []; multi = group.get('SelectionType') == 'Multi'
                active = [i for i, o in enumerate(options) if o.get('IsChecked')]
                default = sum(1 << i for i in active) if multi else next(iter(active), 0)
                groups.append(dict(Name=group['GroupName'], Type='Multi' if multi else 'Single', DefaultSettings=default, Version=0, Priority=0, Options=[option(o['Name'], o.get('ModsJsons')) for o in options]))
        meta = dict(FileVersion=4, Name=data.get('Name'), Author=data.get('Author'), Groups=groups, DefaultData=option('', data.get('SimpleModsList')))
        dest.writestr('meta.json', json.dumps(meta))
    return zipfile.ZipFile(output)
