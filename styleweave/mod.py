"""Read a mod (a .pmp, a .ttmp2, a .zip containing one, or a mod installed in Penumbra), tell what it changes on a character, and write it again with additions. Everything else is kept as it is."""
import copy, hashlib, json, os, re, shutil, tempfile, uuid
from functools import lru_cache
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import numpy as np
from . import dye, hair, lamp, makeup, mdl, races, retouch, skin, sqpack, swing, tex, textures, updates
from .language import txt
norm = lambda n: n.replace('\\', '/').lower()
FOLDER = f'{updates.NAME.lower()}/'
FACE = re.compile(r'^chara/human/c(\d{4})/obj/face/f(\d{4})/texture/c\1f\2_fac_(base|norm|mask)\.tex$')
FACE_MATERIAL = re.compile(r'^chara/human/c(\d{4})/obj/face/f(\d{4})/material/mt_c\1f\2_fac_a\.mtrl$')
PAINT = re.compile(r'^chara/common/texture/decal_(face|equip)/(-?_?decal_\d+)\.tex$')


def carriers(g):
    """Objects of the group that carry files: options, or containers of a combining group."""
    return g.get('Containers') if g.get('Type') == 'Combining' and g.get('Containers') else g.get('Options') or []


def packs_in(z): return [n for n in z.namelist() if norm(n).endswith(('.pmp', '.ttmp2', '.ttmp')) and '__macosx' not in norm(n).split('/') and not norm(n).split('/')[-1].startswith('._')]


class Folder:
    def __init__(self, f): self.f = Path(f); self.names = [str(p.relative_to(self.f)).replace(os.sep, '/') for p in self.f.rglob('*') if p.is_file()]
    def namelist(self): return self.names
    def open(self, n): return open(self.f / n, 'rb')
    def read(self, n): return (self.f / n).read_bytes()
    def close(self): pass
    def __enter__(self): return self
    def __exit__(self, *a): pass


def _open_mod(f):
    if f.is_dir(): return Folder(f)
    z = ZipFile(f); names = set(z.namelist())
    if 'TTMPL.mpl' in names and 'TTMPD.mpd' in names:
        from . import ttmp
        with z: return ttmp.unpack(z)
    return z


class Mod:
    def __init__(self, path, member=None):
        """member: the pack to read in a .zip that contains several."""
        f = self.path = Path(path); z = _open_mod(f)
        if 'meta.json' not in {norm(n) for n in z.namelist()}:
            inside = packs_in(z)
            if not inside: raise ValueError(txt('This file is not a Penumbra pack (.pmp).'))
            from io import BytesIO
            chosen = member if member in inside else inside[0]
            with z:
                z = ZipFile(BytesIO(z.read(chosen)))
                if {'TTMPL.mpl', 'TTMPD.mpd'} <= set(z.namelist()):
                    from . import ttmp
                    with z: z = ttmp.unpack(z)
        self.z = z; self.names = {norm(n): n for n in z.namelist()}; js = lambda n: json.loads(z.read(self.names[n]).decode('utf-8-sig')); self.meta = js('meta.json'); self.version = 4 if self.meta.get('FileVersion') == 4 else 3
        if self.version == 4: self.always = self.meta.get('DefaultData') or {}; self.groups = self.meta.get('Groups') or []
        else: self.group_files = [n for n in sorted(self.names) if re.fullmatch(r'group_[^/]+\.json', n)]; self.always = js('default_mod.json') if 'default_mod.json' in self.names else {}; self.groups = [js(n) for n in self.group_files]
        self.title = self.meta.get('Name') or f.stem; self.added = {}; self.renamed = {}; self.models, self.plans = {}, {}; self.renamed = self._own_names()
    def options(self):
        """(group or None, option) for everything that carries files."""
        yield None, self.always
        for g in self.groups:
            for o in carriers(g): yield g, o
    def files(self):
        """(group, option, path in the game, file of the mod) for every file that is really there."""
        for g, o in self.options():
            for k, v in (o.get('Files') or {}).items():
                if norm(v) in self.names: yield g, o, self.renamed.get(norm(k), norm(k)), self.names[norm(v)]
    def read(self, n): return self.added[n] if n in self.added else self.z.read(n)
    def first(self, key):
        """Content of the first file that replaces this path."""
        return next((self.read(f) for _, _, k, f in self.files() if k == key), None)

    def _own_names(self):
        """{path invented by the mod: usual path} of the textures of faces whose material was changed to read others."""
        r = {}
        for _, _, k, n in self.files():
            if not (m := FACE_MATERIAL.match(k)) or m[1] not in races.RACES: continue
            try:
                if int(m[2]) not in races.face_numbers(m[1]): continue
                raw = self.read(n); usual = makeup.paths(m[1], int(m[2])); maps = textures.material(raw)[2] if lamp.is_skin(raw) else {}
            except (ValueError, OSError, KeyError, TypeError, IndexError): continue
            r.update({norm(maps[s]): usual[kind] for kind, s in makeup.KINDS.items() if s in maps and kind in usual and not FACE.match(norm(maps[s]))})
        return r
    def folded(self, r, f):
        """Content of the model that this mod gives to a face, when each side of it has its own half of the texture."""
        if (r, f) not in self.models: raw = self.first(f'chara/human/c{r}/obj/face/f{f:04}/model/c{r}f{f:04}_fac.mdl'); self.models[r, f] = raw if raw and makeup.asymmetric(raw, r, f) else None
        return self.models[r, f]
    def face(self, n, r, f, kind, side=1, limit=4096):
        """Texture n of face (r, f), laid out on the usual plan."""
        raw = self.folded(r, f)
        if raw is None: return self.read(n)
        if (r, f, side) not in self.plans: self.plans[r, f, side] = makeup.unfold(raw, r, f, side)
        return makeup.flat(np.asarray(textures.decode(self.read(n), limit)), self.plans[r, f, side], kind, np.asarray(textures.decode(sqpack.read(makeup.paths(r, f)['base']), 256)).shape)

    def contents(self):
        """{'hair': {number: races}, 'makeup': {(race, face)}, 'tattoo': {(body, who)}, 'paint': {names}}"""
        r = dict(hair={}, makeup=set(), tattoo=set(), paint=set())
        for _, _, k, _ in self.files():
            if (m := hair.KEY.match(k)) and m[1] in races.RACES: r['hair'].setdefault(int(m[2]), set()).add(m[1])
            elif (m := FACE.match(k)) and m[3] == 'base' and m[1] in races.RACES:
                if int(m[2]) in races.face_numbers(m[1]): r['makeup'].add((m[1], int(m[2])))       # some mods also carry faces that the game does not have
            elif m := PAINT.match(k): r['paint'].add(m[2])
            elif (w := skin.recognise(k)) and w[2] == 'base': r['tattoo'].add(w[:2])
        return r

    # ---------- additions
    def put(self, b, name): n = f'{FOLDER}{hashlib.md5(b).hexdigest()[:10]}_{name}'; self.added[n] = b; self.names[n] = n; return n.replace('/', '\\')
    def option(self, name, files, manipulations=()): return {**(dict(Id=str(uuid.uuid4())) if self.version == 4 else {}), 'Name': name, 'Description': '', 'Priority': 0, 'Files': files, 'FileSwaps': {}, 'Manipulations': list(manipulations)}
    def group(self, name, options, kind='Multi', checked=None, text=''):
        g = {**(dict(Id=str(uuid.uuid4())) if self.version == 4 else dict(Version=0)), 'Name': name, 'Description': text, 'Type': kind, 'Priority': 100, 'DefaultSettings': ((1 << len(options)) - 1 if checked is None else checked) if kind == 'Multi' else checked or 0, 'Options': options}; self.groups.append(g); return g

    def write(self, dest, title=None, details='', only=False):
        """only: nothing of the original is kept, just the additions. Never replaces an existing file."""
        dest = Path(dest)
        if dest.exists(): raise ValueError(txt('This file already exists. Choose another name: a pack is never replaced.'))
        meta = copy.deepcopy({k: v for k, v in self.meta.items() if k not in ('DefaultData', 'Groups', 'Identifier', 'LastWrite', 'Image')}); meta.update(Name=title or self.title, Description='\n'.join(x for x in (self.meta.get('Description') or '', details) if x)); kept = {f for _, _, _, f in self.files()} - set(self.added) if not only else set()
        dest.parent.mkdir(parents=True, exist_ok=True); fd, tmp = tempfile.mkstemp(dir=dest.parent, suffix='.partial'); os.close(fd)
        try:
            with ZipFile(tmp, 'w', ZIP_DEFLATED, compresslevel=2) as z:
                for n, b in self.added.items(): z.writestr(n, b)
                for n in sorted(kept): z.writestr(n, self.read(n))
                js = lambda n, x: z.writestr(n, json.dumps(x, ensure_ascii=False, indent=2))
                if self.version == 4: js('meta.json', {**meta, 'Identifier': str(uuid.uuid4()), 'DefaultData': self.always, 'Groups': self.groups})
                else:
                    js('meta.json', meta); js('default_mod.json', self.always)
                    for i, g in enumerate(self.groups): js(self.group_files[i] if i < len(self.group_files) else f'group_{i + 1:03}_{updates.NAME.lower()}.json', g)
            if os.name != 'nt': os.chmod(tmp, 0o644)
            try: os.link(tmp, dest)       # fails if the file appeared in the meantime
            except FileExistsError: raise ValueError(txt('This file already exists. Choose another name: a pack is never replaced.')) from None
            except OSError:
                with open(dest, 'xb') as b, open(tmp, 'rb') as a: shutil.copyfileobj(a, b)
        finally: os.unlink(tmp)
        return dest


# ---------- hairstyles
def _by_race(g):
    """Is this group a choice of race? One option for each, with the hairstyle of that race only."""
    sets = [{m[1] for k in o.get('Files') or {} if (m := hair.KEY.match(norm(k)))} for o in carriers(g)]; sets = [s for s in sets if s]; return g.get('Type') in ('Multi', 'Single') and len(sets) > 1 and sum(map(len, sets)) == len(set().union(*sets))


def hide_viera_ears(mod, who):
    """The ears of the Viera are models apart, the same for every hairstyle: they are shrunk to nothing inside the head."""
    files = {}
    for r in who:
        for z in range(1, 21):
            k = f'chara/human/c{r}/obj/zear/z{z:04}/model/c{r}z{z:04}_zer.mdl'
            if not races.exists(k): continue
            l, extra = mdl.read(sqpack.read(k)); l = [m for m in l if m.vc]
            for m in l: m.base, m.delta, m.keys = m.base[:0], m.delta[:0], []; m.set(0, np.tile(m.P.mean(0) * [0, 0, 0] + [0, m.P[:, 1].min(), 0], (m.vc, 1)))
            files[k] = mod.put(mdl.write(l, extra['bonebb']), k.split('/')[-1])
    return files
def ears_group(mod, viera):
    """An option of the pack: ears from another mod may already take care of it. Nothing for the Miqo'te: their ears are left out of the hairstyle, and their faces are never touched, since the one the player uses may come from another mod."""
    if viera: mod.group(txt('Ears removed'), [mod.option(txt('Viera: Vanilla ears'), hide_viera_ears(mod, viera))])


quiet = lambda t: None
def add_races(mod, h, a, targets, length=None, say=quiet, no_ears=True, ops=None, colour=('strands', False), ears=True):
    """Hairstyle h, made for race a, also given to the races of targets. Returns the notes of each conversion."""
    notes = {}; done = {}; at = [(g, o, n) for g, o, k, n in mod.files() if k == hair.key(a, h)]; owned = {k: n for _, _, k, n in mod.files()}; can = lambda new, old: dye.of_hair(material(mod, owned, new, old)[1]); dyes = []
    for b in targets:
        every = []; say(txt(races.RACES[b]))
        for g, o, n in at:
            s = swing.Skeletons(mod, o); q = n, b, s.key()
            if q not in done: done[q] = hair.convert(mod.read(n), a, b, h, None, length, no_ears, owned, (ops or {}).get(b, ()), colour, can, ears=ears, skeletons=s)
            raw, wanted, skeleton, notes[b] = done[q]; new = {hair.key(b, h): mod.put(raw, f'c{b}h{h:04}_hir.mdl'), **{p: mod.put(x, p.split('/')[-1]) for p, x in notes[b].get('skeleton', {}).items()}}; est = [dict(Type='Est', Manipulation=dict(**races.for_penumbra(b), SetId=h, Slot='Hair', Entry=skeleton))] if skeleton is not None else []; added_ears = [w for w in wanted if f'_{hair.EARS}' in w[0] and not dye.NAME.search(w[0])]; new.update({p: mod.put(sqpack.read(q), p.split('/')[-1]) for p, q in added_ears}); every += [w for w in wanted if w not in every and w not in added_ears and not dye.NAME.search(w[0])]; dyes += [w for w in wanted if dye.NAME.search(w[0])]
            if g and _by_race(g):
                name = races.RACES[b]; there = next((x for x in g['Options'] if x['Name'] == name), None)
                if there: continue
                g['Options'].append(mod.option(name, new, est))
                if g['Type'] == 'Multi': g['DefaultSettings'] = int(g.get('DefaultSettings') or 0) | 1 << len(g['Options']) - 1
            else: o.setdefault('Files', {}).update(new); o['Manipulations'] = [x for x in o.get('Manipulations') or [] if not (x.get('Type') == 'Est' and x['Manipulation'].get('SetId') == h and {k: x['Manipulation'].get(k) for k in ('Gender', 'Race')} == races.for_penumbra(b))] + est
        for _, o in list(mod.options()):       # materials whose place depends on the race
            f = o.get('Files') or {}; low = {norm(k): v for k, v in f.items()}
            for new, old in every:
                if old in low and new not in owned: f[new] = low[old]
    add_dyes(mod, owned, dyes, say); return notes
def adjust_race(mod, h, b, length=None, say=quiet, ops=(), colour=('strands', False)):
    """Hairstyle h of a race that the mod already has, changed where it is."""
    say(txt(races.RACES[b])); owned = {k: n for _, _, k, n in mod.files()}; can = lambda new, old: dye.of_hair(material(mod, owned, new, old)[1]); done = {}; at = hair.key(b, h)
    for _, o in list(mod.options()):
        for k, v in list((o.get('Files') or {}).items()):
            n = mod.names.get(norm(v))
            if norm(k) != at or not n: continue
            if n not in done: raw, l = hair.adjust(mod.read(n), b, h, length, ops, colour, can); done[n] = mod.put(raw, f'c{b}h{h:04}_hir.mdl'), l
            o['Files'][k] = done[n][0]
    add_dyes(mod, owned, [w for _, l in done.values() for w in l], say)


# ---------- second colour
def material(mod, owned, new, old):
    """(path, content) of the material that the hair would use at new, which is a copy of old when nobody has it."""
    new, old = norm(new), norm(old)
    for p in (new, old):
        if p in owned: return p, mod.read(owned[p])
    for p in (new, old):
        if p.startswith('chara/') and (raw := sqpack.read(p)): return p, raw
    return old, b''
def add_dyes(mod, owned, wanted, say=quiet):
    """Materials and pictures of the second colour, beside those that they copy: an option that changes the pictures of the hair keeps working. wanted: [(new material, material that it copies)]"""
    done = mod.__dict__.setdefault('dyes', {})
    def beside(p):
        """[(option, file or None for the one of the game)] that give this path. What the options do not always give is completed for everyone."""
        l = [(o, n) for _, o, k, n in list(mod.files()) if k == p]; return l if any(o is mod.always for o, _ in l) or not (p.startswith('chara/') and sqpack.read(p)) else [(mod.always, None), *l]
    def give(o, p, n): o.setdefault('Files', {})[p] = n; [o.setdefault(k, v) for k, v in (('FileSwaps', {}), ('Manipulations', []))]
    for new, old in dict.fromkeys(wanted):
        m = dye.NAME.search(new); c = dye.number(m[1]); source = material(mod, owned, dye.NAME.sub('.mtrl', new), old)[0]
        for o, n in beside(source):
            raw = mod.read(n) if n else sqpack.read(source)
            if not dye.of_hair(raw): give(o, new, mod.put(raw, new.split('/')[-1])); continue
            raw, p, q = dye.material(raw, c); give(o, new, mod.put(raw, new.split('/')[-1]))
            for o2, n2 in beside(p):
                if (n2 or p, c) not in done:
                    say(txt('Second colour')); a = dye.picture(mod.read(n2) if n2 else sqpack.read(p), c)
                    if a is None: raise ValueError(txt('The second colour cannot be placed on this hairstyle.'))
                    same = hashlib.md5(a).digest(), a.shape       # options that only place the highlights elsewhere give the same picture
                    if same not in done: done[same] = mod.put(tex.tex(a), q.split('/')[-1])
                    done[n2 or p, c] = done[same]
                give(o2, q, done[n2 or p, c])


def renumber(mod, h, n):
    """The whole mod moved from hairstyle h to hairstyle n, for every race it has."""
    old, new = f'h{h:04}'.encode(), f'h{n:04}'.encode(); seen, bones, wanted, given = {}, {}, {}, []; owned = {k for _, _, k, _ in mod.files()}
    def moved(x):       # only the pictures of the mod take the new number; those of the game stay where they are
        p = x[0].decode('latin-1').lower(); return x[1] + new + x[2].replace(old, new) if {p, '/--'.join(p.rsplit('/', 1))} & owned else x[0]
    for _, o in list(mod.options()):
        f = o.get('Files') or {}; r = {}; before = {}; given.append((r, before))
        for k, v in f.items():
            first = norm(k); m = re.match(r'^(chara/human/c(\d{4})/obj/hair/)h(\d{4})(/.*)$', norm(k)); file = mod.names.get(norm(v)); a = m and m[2]
            if m and int(m[3]) == h:
                k = m[1] + new.decode() + m[4].replace(old.decode(), new.decode())
                if file and k.endswith('.mdl'):
                    if (file, a) not in seen: raw, l, bones[a], _ = hair.convert(mod.read(file), a, a, h, n, skeletons=swing.Skeletons(mod, o)); wanted.update(l); seen[file, a] = mod.put(raw, f'c{a}h{n:04}_hir.mdl')
                    v = seen[file, a]
            if file and k.endswith('.mtrl'):
                if file not in seen: b = mod.read(file); c = re.sub(rb'(chara/human/c\d{4}/obj/hair/)' + old + rb'(/texture/[^\0]+)', moved, b); seen[file] = v if b == c else mod.put(c, Path(k).name)
                v = seen[file]
            r[k] = before[first] = v
        o['Files'] = r; known = set()
        for x in o.get('Manipulations') or []:
            q = x.get('Manipulation') or {}
            if x.get('Type') == 'Est' and q.get('Slot') == 'Hair' and q.get('SetId') == h: q['SetId'] = n; known.add((q.get('Gender'), q.get('Race')))
        for k in r:       # the new number may have another skeleton in the game
            if (m := hair.KEY.match(k)) and int(m[2]) == n and bones.get(m[1]) is not None and tuple((w := races.for_penumbra(m[1])).values()) not in known: o['Manipulations'] = [*(o.get('Manipulations') or []), dict(Type='Est', Manipulation=dict(**w, SetId=n, Slot='Hair', Entry=bones[m[1]]))]
    now = {norm(k) for r, _ in given for k in r}
    for new, old in wanted.items():       # not the same races share both numbers, and the game has no material of its own there
        if new in now: continue
        if old in owned: [r.update({new: before[old]}) for r, before in given if old in before]
        elif raw := sqpack.read(old): mod.always.setdefault('Files', {})[new] = mod.put(raw, new.split('/')[-1])


# ---------- makeup
def nearest_face(have, to): return min(have, key=lambda x: (races.woman(x[0]) != races.woman(to[0]), x[1] % 100 != to[1] % 100, x))
def add_faces(mod, targets, source=None, whole=False, strength=1., side=1, say=quiet, ops=None):
    """The makeup of the mod, also given to the faces of targets: [(race, face)]. source: the face it is taken from; by default, of the race asked or the first, the one with the same number."""
    have = sorted(mod.contents()['makeup']); owned = {k for _, _, k, _ in mod.files()}; done = {}
    if not have: raise ValueError(txt('This mod does not change the skin of a face.'))
    for rb, fb in targets:
        say(f'{txt(races.RACES[rb])} · {fb}'); ra, fa = source or nearest_face(have, (rb, fb))
        moved = retouch.slide(retouch.face(rb, fb), (ops or {}).get((rb, fb), ()))
        for g, o, k, n in list(mod.files()):
            for kind, p in makeup.paths(ra, fa).items():
                q = makeup.paths(rb, fb).get(kind)
                if k != p or not q or q in owned: continue
                if (n, q) not in done: done[n, q] = mod.put(tex.tex(retouch.redraw(makeup.convert(mod.face(n, ra, fa, kind, side), ra, fa, rb, fb, kind, whole, strength), moved and np.asarray(textures.decode(sqpack.read(q))), moved, kind)), q.split('/')[-1])
                o['Files'][q] = done[n, q]


# ---------- tattoos
def nearest_skin(have, to): return min(have, key=lambda x: (x[0] != to[0], x[0].startswith('Game'), x[1] != to[1], x))
class Bodies:
    """Bodies, bare skins and plans already read, kept for the next conversion."""
    def __init__(self, mods, cache=None): self.mods, self.cache, self.b, self.s, self.p, self.known = mods, Path(cache) if cache else None, {}, {}, {}, None
    def body(self, n):
        if n not in self.b: self.b[n] = skin.mannequin(n[1:]) if n.startswith('@') else skin.read_body(n, self.mods)       # @0201: the figure of the previews
        return self.b[n]
    def skins(self, n, who, kind, most=6):
        if (n, who, kind) not in self.s: self.s[n, who, kind] = skin.skins(n, who, kind, self.mods, most)
        return self.s[n, who, kind]
    def usable(self):
        """{body: those whose skin is there}, for the bodies of which the shape and the bare skin were found."""
        if self.known is None:
            self.known = {}
            for n, (*_, l) in skin.BODIES.items():
                try: self.body(n)
                except (ValueError, OSError, KeyError): continue
                there = skin.held(n, self.mods); w = [w for w, f in l.items() if there is None or skin.plain(f['base']) in there]
                if w: self.known[n] = w
        return self.known
    def plan(self, a, b, side=1):
        if (a, b, side) in self.p: return self.p[a, b, side]
        A, B = self.body(a), self.body(b); f = self.cache and self.cache / (hashlib.md5(b''.join(x[k].tobytes() for x in (A, B) for k in ('P', 'UV', 'T')) + f'{side} {skin.VERSION}'.encode()).hexdigest() + '.npz')
        if f and f.is_file():
            with np.load(f) as z: r = z['at'], z['keep']
        else:
            r = skin.where(A, B, side=side)
            if f: f.parent.mkdir(parents=True, exist_ok=True); t = f.with_name(f'{os.getpid()}_{f.name}'); np.savez_compressed(t, at=r[0].astype('f4'), keep=r[1].astype('f4')); os.replace(t, f)
        self.p[a, b, side] = r; return r


def lights(mod, skin_of):
    """{material file: colour of its light or None} for the materials of this skin that the mod gives."""
    r = {}
    for _, _, k, n in mod.files():
        if not k.endswith('.mtrl') or '/obj/body/' not in k or n in r: continue
        raw = mod.read(n)
        if lamp.is_skin(raw) and any((w := skin.recognise(p)) and w[2] != 'mask' and w[:2] == skin_of for p in textures.material(raw)[2].values()): r[n] = lamp.light(raw)
    return r if any(r.values()) else {}


def _unlit(a, kind, shines):
    if kind == 'norm' and shines: a = a.copy(); a[..., 3] = 0
    return a
def add_skins(mod, targets, bodies, source=None, whole=False, strength=1., side=1, say=quiet, ops=None):
    """The tattoos of the mod, also given to the bodies of targets: [(body, who)]. source: the (body, who) they are taken from; by default the closest one. Returns what was done: {target: kinds}."""
    files = [(o, k, n, skin.recognise(k)) for _, o, k, n in mod.files()]; have = sorted({w[:2] for *_, w in files if w}); owned = {skin.plain(k) for _, k, _, _ in files}; done, report, ready = {}, {}, {}
    if not have: raise ValueError(txt('This mod does not change the skin of a body.'))
    picture = lru_cache(4)(lambda n: None if (a := textures.decode(mod.read(n))) is None else np.asarray(a))
    def beside(o, a, kind):
        """The other textures of the same tattoo: [(content, bare skins, kind)], those of the same option first."""
        r = []
        for x in ('base', 'norm'):
            l = [(p is not o, i, n) for i, (p, _, n, w) in enumerate(files) if w == (*a, x)]
            if x != kind and l and (new := picture(min(l)[2])) is not None: r.append((new, [c for *_, c in bodies.skins(*a, x)], x))
        return r
    for nb, wb in targets:
        say(f'{txt(skin.LABELS[nb])} · {txt(wb)}'); na, wa = source or nearest_skin(have, (nb, wb)); report[nb, wb] = kinds = set(); here = lights(mod, (na, wa)); of = skin.material(nb, wb, bodies.mods) if here else None; shines = bool(of and lamp.can_shine(of[1])); fixes = (ops or {}).get((nb, wb), ()); moved = retouch.slide(retouch.on_dummy(bodies, nb, wb, skin.dummy_of(nb, wb)), fixes, side=side) if fixes else None
        for o, k, n, w in files:
            if shines and n in here and of[0] not in owned:       # the light of the tattoo, in the material of the new body
                if (n, of[0]) not in done: done[n, of[0]] = mod.put(lamp.lit(of[1], here[n]) if here[n] else of[1], of[0].split('/')[-1])
                o['Files'][of[0]] = done[n, of[0]]; kinds.add('light')
            if not w or w[:2] != (na, wa): continue
            kind = w[2]; q = skin.BODIES[nb][3][wb][kind]
            if skin.plain(q) in owned: continue
            if (n, q) not in done:
                own, bare = bodies.skins(nb, wb, kind, 1), [c for *_, c in bodies.skins(na, wa, kind)]; new = picture(n); done[n, q] = None
                if own and new is not None and (bare or whole):
                    if (n, na, wa) not in ready: ready.clear(); ready[n, na, wa] = skin.base_of(new, bare, kind, skin.zone_of(beside(o, (na, wa), kind)) if kind != 'base' and skin.without(new, bare)[1] > makeup.KNOWN else None) if bare else (new, None)
                    old, only = ready[n, na, wa]; done[n, q] = mod.put(tex.tex(retouch.redraw(skin.convert(new, old, own[0][2], bodies.plan(na, nb, side), kind, whole, strength, None if whole else only, shines), _unlit(own[0][2], kind, shines), moved, kind)), q.split('/')[-1])
            if done[n, q]: o['Files'][q] = done[n, q]; kinds.add(kind)
    return report
