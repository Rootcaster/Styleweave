"""Reader / writer for the Havok "binary tagfile" (version 3) used by FFXIV in .pap and .sklb files
(version 3 for the game files, version 5 for mod .pap files exported with the Havok SDK 2014).

Format (observed on game files, cross-checked with Inseok Lee's MIT reader used in Physis):
  signature 0xCAB00D1E 0xD011FACE, then a series of items introduced by a compact integer:
    1 = file info (version), 2 = type definition, 4 = remembered object, 7 = end.
  Compact integer: 1st byte = sign (bit 0), 6 value bits, bit 7 = continued; next bytes 7 bits each.
  String: compact length + bytes, or negative index to a string already seen (0 = "string", 1 = "").
  Object: type index, bit field of the members present (parents first), then the values.
  Array of structures: stored "by columns" (one bit field, then one array per member present).

The writer reproduces exactly the same bytes as the original file (checked by selftest), which makes it possible
to modify one object (e.g. the data of an animation) and write the rest back unchanged.
"""
import struct

VOID, BYTE, INT, REAL, VEC4, VEC8, VEC12, VEC16, OBJECT, STRUCT, STRING = range(11)
ARRAY, TUPLE = 0x10, 0x20
VECN = {VEC4: 4, VEC8: 8, VEC12: 12, VEC16: 16}


class Type:
    def __init__(self, name, version, parent, members):
        self.name, self.version, self.parent, self.own = name, version, parent, members
        self._all = None

    def members(self, types):
        if self._all is None:
            self._all = (types[self.parent].members(types) if self.parent else []) + self.own
        return self._all


class Obj:
    """Object or structure: type + values of the members present (dict name -> value, in type order)."""
    def __init__(self, type_, vals):
        self.type, self.vals = type_, vals

    def __getitem__(self, k): return self.vals[k]
    def __setitem__(self, k, v): self.vals[k] = v
    def __contains__(self, k): return k in self.vals
    def get(self, k, d=None): return self.vals.get(k, d)
    def __repr__(self): return f'<{self.type.name} {list(self.vals)}>'


class IntArray(list):
    """Array of integers; `hint` is the integer that precedes it in the file (element size in bytes?)."""
    hint = 4


class Ref(int):
    """Reference to a remembered object (index into Tagfile.objects; 0 = null)."""


class StructArray(list):
    """Array of structures (list of Obj); keeps the type and the order of the members present."""
    type = None
    present = None


class Tagfile:
    def __init__(self):
        self.version = 3
        self.types = [Type('object', 0, 0, [])]
        self.objects = [None]          # index 0 = null; references point here
        self.events = []               # original order: ('type', i) / ('obj', i)
        self.tail = b''
        self.sdk, self.sdk_extra, self.end_tag = None, b'', True

    # ---------- convenience access ----------
    def find(self, type_name):
        return [o for o in self.objects[1:] if self.isa(o.type, type_name)]

    def isa(self, t, name):
        while True:
            if t.name == name: return True
            if not t.parent: return False
            t = self.types[t.parent]

    def deref(self, r): return self.objects[r] if r else None

    def type_named(self, name):
        for t in self.types:
            if t.name == name: return t
        raise KeyError(name)


# ================= reading =================
class _R:
    def __init__(self, b): self.b, self.p = b, 0

    def u8(self):
        v = self.b[self.p]; self.p += 1; return v

    def take(self, n):
        v = self.b[self.p:self.p + n]; self.p += n; return v

    def pint(self):
        x = self.u8(); neg = x & 1; r = (x & 0x7f) >> 1; sh = 6
        while x & 0x80:
            x = self.u8(); r |= (x & 0x7f) << sh; sh += 7
        return -r if neg else r

    def f32(self, n=1):
        v = struct.unpack_from(f'<{n}f', self.b, self.p); self.p += 4 * n; return v


def parse(data):
    r = _R(data); tf = Tagfile(); strings = ['string', '']
    assert struct.unpack_from('<II', data, 0) == (0xCAB00D1E, 0xD011FACE), 'not a Havok tagfile'
    r.p = 8

    def rstr():
        n = r.pint()
        if n < 0: return strings[-n]
        s = r.take(n).decode('latin1'); strings.append(s); return s

    def bits(n):
        raw = r.take((n + 7) // 8)
        return [(raw[i >> 3] >> (i & 7)) & 1 for i in range(n)]

    def rstruct(t):
        ms = t.members(tf.types); nearby = bits(len(ms)); o = Obj(t, {})
        for m, on in zip(ms, nearby):
            if on: o.vals[m[0]] = rval(m)
        return o

    def rarray(m, n):
        base = m[1] & 0xf
        if base == STRING: return [rstr() for _ in range(n)]
        if base == STRUCT:
            t = tf.type_named(m[3]); ms = t.members(tf.types); nearby = bits(len(ms))
            out = StructArray(Obj(t, {}) for _ in range(n)); out.type = t; out.present = [mm[0] for mm, on in zip(ms, nearby) if on]
            for mm, on in zip(ms, nearby):
                if on:
                    assert not mm[1] & TUPLE
                    if mm[1] & ARRAY:      # array of arrays: one count per element
                        for o in out: o.vals[mm[0]] = rarray(mm, r.pint())
                    else:
                        for o, v in zip(out, rarray(mm, n)): o.vals[mm[0]] = v
            return out
        if base == OBJECT: return [Ref(r.pint()) for _ in range(n)]
        if base == BYTE: return bytes(r.take(n))
        if base == INT:
            a = IntArray(); a.hint = r.pint() if tf.version >= 3 else 4
            a.extend(r.pint() for _ in range(n)); return a
        if base == REAL: return list(r.f32(n)) if n else []
        if base in VECN: return [r.f32(VECN[base]) for _ in range(n)]
        raise NotImplementedError(m)

    def rval(m):
        t = m[1]
        if t & TUPLE: return rarray(m, m[2])
        if t & ARRAY: return rarray(m, r.pint())
        if t == BYTE: return r.u8()
        if t == INT: return r.pint()
        if t == REAL: return r.f32()[0]
        if t == STRING: return rstr()
        if t == OBJECT: return Ref(r.pint())
        if t == STRUCT: return rstruct(tf.type_named(m[3]))
        if t in VECN: return r.f32(VECN[t])
        raise NotImplementedError(m)

    while True:
        if r.p >= len(data):
            tf.end_tag = False; break
        tag = r.pint()
        if tag == 1:
            tf.version = r.pint(); assert tf.version in (3, 5), tf.version
            if tf.version >= 4:                      # mod files (Havok SDK 2014): SDK name + 6 fixed bytes
                tf.sdk = rstr(); tf.sdk_extra = bytes(r.take(6))
        elif tag == 2:
            name = rstr(); ver = r.pint(); parent = r.pint(); n = r.pint(); ms = []
            for _ in range(n):
                mn = rstr(); mt = r.pint(); tup = r.pint() if mt & TUPLE else 0
                cls = rstr() if (mt & 0xf) in (OBJECT, STRUCT) else None
                ms.append((mn, mt, tup, cls))
            tf.types.append(Type(name, ver, parent, ms)); tf.events.append(('type', len(tf.types) - 1))
        elif tag == 4:
            t = tf.types[r.pint()]; tf.objects.append(rstruct(t)); tf.events.append(('obj', len(tf.objects) - 1))
        elif tag == 7:
            tf.end_tag = True; break
        else:
            raise NotImplementedError(f'item {tag} at {r.p}')
    tf.tail = bytes(data[r.p:])
    return tf


# ================= writing =================
def serialize(tf):
    out = bytearray(struct.pack('<II', 0xCAB00D1E, 0xD011FACE)); strings = {'': 1}; nstr = [2]

    def pint(v):
        neg = v < 0; v = abs(v); x = ((v & 0x3f) << 1) | neg; v >>= 6
        while v:
            out.append(x | 0x80); x = v & 0x7f; v >>= 7
        out.append(x)

    def wstr(s):
        if s in strings and s != '': pint(-strings[s]); return
        if s == '' and strings.get('__empty_seen'): pint(-1); return
        b = s.encode('latin1'); pint(len(b)); out.extend(b)
        if s == '': strings['__empty_seen'] = True
        else: strings[s] = nstr[0]
        nstr[0] += 1

    def bits(flags):
        raw = bytearray((len(flags) + 7) // 8)
        for i, f in enumerate(flags):
            if f: raw[i >> 3] |= 1 << (i & 7)
        out.extend(raw)

    def wstruct(o):
        ms = o.type.members(tf.types); bits([m[0] in o.vals for m in ms])
        for m in ms:
            if m[0] in o.vals: wval(m, o.vals[m[0]])

    def warray(m, a):
        base = m[1] & 0xf
        if base == STRING:
            for s in a: wstr(s)
        elif base == STRUCT:
            t = tf.type_named(m[3]); ms = t.members(tf.types)
            present = a.present if isinstance(a, StructArray) else [mm[0] for mm in ms if a and mm[0] in a[0].vals]
            bits([mm[0] in present for mm in ms])
            for mm in ms:
                if mm[0] in present:
                    if mm[1] & ARRAY:
                        for o in a: pint(len(o.vals[mm[0]])); warray(mm, o.vals[mm[0]])
                    else:
                        warray(mm, [o.vals[mm[0]] for o in a])
        elif base == OBJECT:
            for v in a: pint(v)
        elif base == BYTE: out.extend(bytes(a))
        elif base == INT:
            if tf.version >= 3: pint(getattr(a, 'hint', 4))
            for v in a: pint(v)
        elif base == REAL: out.extend(struct.pack(f'<{len(a)}f', *a))
        elif base in VECN:
            for v in a: out.extend(struct.pack(f'<{VECN[base]}f', *v))
        else: raise NotImplementedError(m)

    def wval(m, v):
        t = m[1]
        if t & TUPLE: warray(m, v)
        elif t & ARRAY: pint(len(v)); warray(m, v)
        elif t == BYTE: out.append(v)
        elif t == INT: pint(v)
        elif t == REAL: out.extend(struct.pack('<f', v))
        elif t == STRING: wstr(v)
        elif t == OBJECT: pint(v)
        elif t == STRUCT: wstruct(v)
        elif t in VECN: out.extend(struct.pack(f'<{VECN[t]}f', *v))
        else: raise NotImplementedError(m)

    pint(1); pint(tf.version)
    if tf.version >= 4:
        wstr(tf.sdk); out.extend(tf.sdk_extra)
    for kind, i in tf.events:
        if kind == 'type':
            t = tf.types[i]; pint(2); wstr(t.name); pint(t.version); pint(t.parent); pint(len(t.own))
            for mn, mt, tup, cls in t.own:
                wstr(mn); pint(mt)
                if mt & TUPLE: pint(tup)
                if cls is not None: wstr(cls)
        else:
            o = tf.objects[i]; pint(4); pint(tf.types.index(o.type)); wstruct(o)
    if tf.end_tag: pint(7)
    return bytes(out) + tf.tail


def dump(tf, maxlen=6):
    """Readable summary of the objects."""
    def short(v):
        if isinstance(v, (bytes, bytearray)): return f'<{len(v)} octets>'
        if isinstance(v, Obj): return '{' + ', '.join(f'{k}={short(x)}' for k, x in v.vals.items()) + '}'
        if isinstance(v, list):
            return f'[{len(v)}: ' + ', '.join(short(x) for x in v[:maxlen]) + (' …' if len(v) > maxlen else '') + ']'
        if isinstance(v, tuple): return '(' + ', '.join(f'{x:.4g}' for x in v) + ')'
        if isinstance(v, Ref): return f'->#{int(v)}'
        if isinstance(v, float): return f'{v:.6g}'
        return repr(v)
    for i, o in enumerate(tf.objects[1:], 1):
        print(f'#{i} {o.type.name}')
        for k, v in o.vals.items(): print(f'    {k} = {short(v)}')
