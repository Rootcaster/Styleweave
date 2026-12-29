"""Right of the preview: the tools that correct what is shown. Below it: the races, faces or bodies."""
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QCursor, QPainter, QPainterPath, QPen, QPixmap, QTransform
from .window import *
from . import dye, preview, renderer, retouch



def bucket_cursor(ratio=1.):
    """Paint bucket that pours: the tip of the paint is the point that is clicked. Same drawing as the brush of viewer.py, with a white edge."""
    s = 36; m = QPixmap(round(s * ratio), round(s * ratio)); m.setDevicePixelRatio(ratio); m.fill(Qt.transparent); q = QPainter(m); q.setRenderHint(QPainter.Antialiasing); q.translate(2, s - 3)       # the origin is the tip
    paint, pail, mouth, handle = (QPainterPath() for _ in range(4)); paint.moveTo(0, 0); paint.cubicTo(-1, -7, 0, -17, 6, -21); paint.lineTo(12, -16); paint.cubicTo(6, -14, 4, -8, 0, 0); turn = QTransform().translate(16, -16).rotate(-48)
    pail.moveTo(-8, -7); pail.lineTo(8, -7); pail.lineTo(6, 9); pail.quadTo(0, 11.5, -6, 9); pail.closeSubpath(); mouth.addEllipse(QPointF(0, -7), 8, 2.8); handle.moveTo(-8, -7); handle.cubicTo(-6, -17, 6, -17, 8, -7); pail, mouth, handle = (turn.map(x) for x in (pail, mouth, handle))
    pen = lambda c, w: QPen(QColor(c), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    for x in (handle, pail, mouth, paint): q.strokePath(x, pen('white', 4.5))
    q.strokePath(handle, pen('#16161c', 1.6)); q.setPen(pen('#16161c', 1.4))
    for x, c in ((pail, '#c9ccd6'), (mouth, own.PALETTE[2]), (paint, own.PALETTE[2])): q.setBrush(QColor(c)); q.drawPath(x)
    q.end(); return QCursor(m, 2, s - 3)


class Choices(QWidget):
    """What the item can be given to, in columns. A box gives it; a name shows it."""
    changed = Signal(); pointed = Signal(object)
    def __init__(self):
        super().__init__(); self.boxes, self.names, self.heads = {}, {}, []; self.inside = QHBoxLayout(); self.inside.setContentsMargins(0, 0, 0, 0); self.inside.setSpacing(26); self.setLayout(self.inside); self.quiet = False
    def fill(self, groups, chosen, current, rows=4):
        empty(self.inside); self.boxes, self.names, self.heads = {}, {}, []; self.quiet = True
        for title, l in groups:
            g = QGridLayout(); g.setHorizontalSpacing(4); g.setVerticalSpacing(2); h = QCheckBox(title); h.setObjectName('group'); h.setTristate(True); h.clicked.connect(lambda _, h=h, l=l: self.all(l, h)); w = -(-len(l) // rows); g.addWidget(h, 0, 0, 1, 2 * w); self.heads.append((h, [t for _, t in l]))
            for k, (name, t) in enumerate(l):
                b = QCheckBox(); b.setAccessibleName(name); b.setChecked(t in chosen); b.toggled.connect(lambda _, t=t: self._one(t)); n = QPushButton(name); n.setObjectName('choice'); n.setCheckable(True); n.setChecked(t == current); n.clicked.connect(lambda _, t=t: self.point(t)); self.boxes[t], self.names[t] = b, n; c = QHBoxLayout(); c.setSpacing(0); c.setContentsMargins(0, 0, 8, 0); c.addWidget(b); c.addWidget(n, 1); g.addLayout(c, 1 + k % rows, k // rows)
            g.setRowStretch(rows + 1, 1); self.inside.addLayout(g)
        self.inside.addStretch(1); self.quiet = False; self._sum()
    def chosen(self): return [t for t, b in self.boxes.items() if b.isChecked()]
    def point(self, t): [n.setChecked(x == t) for x, n in self.names.items()]; self.pointed.emit(t)
    def check(self, l, on):
        self.quiet = True; [self.boxes[t].setChecked(on) for t in l]; self.quiet = False; self._sum(); self.changed.emit()
    def tick(self, t): self.quiet = True; self.boxes[t].setChecked(True); self.quiet = False; self._sum()
    def all(self, l, h): self.check([t for _, t in l], not all(self.boxes[t].isChecked() for _, t in l))
    def _one(self, t):
        if not self.quiet: self._sum(); self.changed.emit()
    def _sum(self):
        for h, l in self.heads: n = sum(self.boxes[t].isChecked() for t in l); h.setCheckState(Qt.Checked if n == len(l) else Qt.PartiallyChecked if n else Qt.Unchecked)


class Workshop:
    """Tools of the page of a mod. self.trial: correction being set, seen but not kept yet."""
    tool = None; trial = None; spot = None; inputs = {}; stroke = None; live = None
    kept = {}       # settings of the tools, from one use to the next

    def _build_tools(self):
        self.v2.spot_clicked.connect(self.clicked_at); self.v2.pulled.connect(self.pull); self.v2.rubbed.connect(self.rub); self.t_tools = label('', 'q'); self.tools = QVBoxLayout(); self.tools.setSpacing(8); self.tools.setContentsMargins(0, 0, 4, 0); inside = page(self.tools); s = QScrollArea(); s.setWidgetResizable(True); s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); s.setWidget(inside); self.bench = page(column(self.t_tools, s, margin=14)); self.bench.setObjectName('card'); self.bench.setMinimumWidth(320); self.bench.setMaximumWidth(430); self.wait = QTimer(self); self.wait.setSingleShot(True); self.wait.setInterval(300); self.wait.timeout.connect(self.try_out); return self.bench
    def fixes(self, t=None):
        """Corrections kept for a target."""
        return self.p.of(self.item)['edits'].get(key_of(t or self.target), []) if self.p and self.item and (t or self.target) else []
    def on_skin(self): return self.item.kind != 'hair'
    def shared_sides(self): return self.item.kind == 'makeup' or self.item.kind == 'tattoo' and bool(skin_shared(self.target))
    def pick(self, tool): self.tool, self.trial, self.spot, self.stroke = tool, None, None, None; self.show_tools(); self.show_target()

    def show_tools(self):
        """The list of the tools, or the settings of the one that is used."""
        empty(self.tools); self.inputs = {}; self.wait.stop(); self.v2.brush = self.tool if self.target and self.tool in ('drag', *retouch.RUBBED) else None; self.target and self.tool == 'fill' and self.v2.setCursor(bucket_cursor(self.v2.devicePixelRatioF())); self.v2.point = None if self.spot is None or not self.target else self._seen(self.spot)
        if not self.p or not self.item: return
        i, t = self.item, self.target; self.t_tools.setText(txt('Correct: {name}', name=i.name(t)) if t else txt('Tools'))
        if not t: self.tools.addWidget(label('Click a name below to see the result and correct it.', 's')); self.tools.addStretch(1); return
        if not self.tool:
            self.tools.addWidget(label('Each race has its own corrections.' if i.kind != 'tattoo' else 'Each body has its own corrections.', 's'))
            for title, l in retouch.GROUPS[i.kind].items():
                self.tools.addWidget(label(title, 'eyebrow')); g = QGridLayout(); g.setSpacing(5); g.setColumnStretch(0, 1); g.setColumnStretch(1, 1)
                for k, x in enumerate(l): b = make_button(retouch.TOOLS[x][0], lambda x=x: self.pick(x), help_text=retouch.TOOLS[x][1]); b.setObjectName('catalogTool'); b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); g.addWidget(b, k // 2, k % 2)
                self.tools.addLayout(g)
            n = len(self.fixes()); self.tools.addWidget(label(txt('Corrections made') + f' ({n})', 'eyebrow')); a, b = make_button('Copy to the other checked ones', self.copy_fixes), make_button('Remove them all', lambda: self.keep_fixes([], 'Remove them all')); a.setEnabled(bool(n) and i.kind != 'tattoo' and any(x != t for x in self.p.of(i)['to'])); b.setEnabled(bool(n)); a.setVisible(i.kind != 'tattoo'); self.tools.addWidget(a); self.tools.addWidget(b); self.tools.addStretch(1); return
        o = self.tool; self.tools.addWidget(make_button('‹ All tools', lambda: self.pick(None))); self.tools.addWidget(label(retouch.TOOLS[o][0], 'q')); self.tools.addWidget(label(self._advice(o), 's')); s = self.kept.get((i.kind, o), {})
        def number(name, key, low, high, usual, unit='', step=1.):
            q = QSlider(Qt.Horizontal); q.setRange(0, round((high - low) / step)); q.setAccessibleName(txt(name)); b = QDoubleSpinBox(); b.setDecimals(0 if step >= 1 else 1); b.setRange(low, high); b.setSingleStep(step); b.setSuffix(' ' + unit if unit else ''); b.setValue(s.get(key, usual)); q.setValue(round((b.value() - low) / step)); q.valueChanged.connect(lambda v: b.setValue(low + v * step) if abs(b.value() - low - v * step) > step / 2 else None)
            def follow(v): was = q.blockSignals(True); q.setValue(round((v - low) / step)); q.blockSignals(was); self._set()
            b.valueChanged.connect(follow); self.inputs[key] = b; self.tools.addWidget(label(name)); self.tools.addLayout(row(q, b))
        def box(name, key, usual): b = QCheckBox(txt(name)); b.setChecked(s.get(key, usual)); b.toggled.connect(lambda _: (self._set(), key == 'local' and self._radius())); self.inputs[key] = b; self.tools.addWidget(b); return b
        self.radius = None; mm = lambda names, most: [number(n, k, -most, most, 0, 'mm', .5) for k, n in enumerate(names)]
        if o == 'ears' and not retouch.ears_of(t): self.tools.addWidget(label('The ears of this race are not in its face: use the tools of the mouse.', 'warn')); self.tools.addStretch(1); self.inputs = {}; return
        if o == 'ears': c = QComboBox(); [c.addItem(txt(n), k) for k, n in retouch.SIDES]; c.setCurrentIndex(max(c.findData(s.get('side', 'behind')), 0)); c.currentIndexChanged.connect(lambda _: self._set()); self.inputs['side'] = c; self.tools.addWidget(c); number('Gap', 'v', .5, 15, 2, 'mm', .5)
        elif o == 'skull': number('Distance from the skin', 'v', .5, 15, 2, 'mm', .5)
        elif o == 'move': mm(('Inward or outward' if self.shared_sides() else 'Left or right', 'Down or up', 'Back or front'), 60 if i.kind != 'makeup' else 30)
        elif o == 'turn': [number(n, k, -45, 45, 0, '°') for k, n in enumerate(('Tilt forward or back', 'Turn around itself', 'Tilt sideways'))]
        elif o == 'size': [number(n, k, -60, 60, 0, '%') for k, n in enumerate(('Width', 'Height', 'Depth'))]
        elif o == 'volume': number('Distance', 'v', -30, 30, 0, 'mm', .5)
        elif o == 'grow': number('Size', 'v', -70, 150, 0, '%')
        elif o == 'spin': number('Angle', 'v', -180, 180, 0, '°')
        elif o in retouch.RUBBED: number('Strength', 'v', 10, 100, 60 if o == 'smooth' else 100, '%', 5) if o in ('smooth', 'dye') or self.on_skin() else None
        spots = o in ('move', 'turn', 'size', 'volume', 'grow', 'spin')
        if spots:
            always = i.kind == 'tattoo' or o in ('grow', 'spin')
            if not always: box('Only around the clicked point', 'local', False)
            self.always = always
        if spots or o in ('drag', *retouch.RUBBED): number('Radius', 'r', .3, 40, dict(erase=1, smooth=3, dye=1.5, undye=1.5).get(o, 5 if i.kind != 'makeup' else 2), 'cm', .1); self.radius = self.inputs['r']
        if o == 'fill': box('Take the colour off the strand instead', 'off', False)
        if o not in ('ears', 'skull'):
            if self.shared_sides(): self.tools.addWidget(label('Both sides share the same picture: they change together.', 's'))
            else: box('Do the same on the other side', 'mirror', False)
        self._radius()
        for prior in reversed(self.fixes()):
            if prior.get('tool') != o or 'amount' not in prior:
                continue
            amount = prior['amount']
            values = amount if isinstance(amount, list) else [amount]
            keys = range(3) if len(values) == 3 else ['v']
            if len(values) == len(keys) and all(k in self.inputs for k in keys):
                def recall():
                    for k, value in zip(keys, values):
                        self.inputs[k].setValue(value)
                self.tools.addWidget(label(' · '.join(f'{value:g}' for value in values), 's'))
                self.tools.addWidget(make_button('Reuse values', recall))
                self.tools.addWidget(label('Apply adds a new correction.', 's'))
            break
        if o not in ('drag', 'lock', 'fill', *retouch.RUBBED): self.tools.addLayout(row(make_button('Cancel', lambda: self.pick(None)), make_button('Apply', self.apply, True)))
        self.tools.addStretch(1)
        if o in ('ears', 'skull'): self.wait.start()       # their effect is seen at once
    def _advice(self, o):
        if o in ('grow', 'spin') or o == 'move' and self.item.kind == 'tattoo': return 'Click the drawing in the result to set the centre, then set the values.'
        return retouch.TOOLS[o][1] if o != 'erase' or not self.on_skin() else 'Rub the drawing you want to remove. The skin stays.'
    def _radius(self):
        if self.radius is not None and self.tool in ('move', 'turn', 'size', 'volume', 'grow', 'spin'): self.radius.setEnabled(self.always or self.inputs['local'].isChecked())
    def _set(self):
        """A setting changed."""
        self.kept[self.item.kind, self.tool] = {**self.kept.get((self.item.kind, self.tool), {}), **{k: x.isChecked() if isinstance(x, QCheckBox) else x.currentData() if isinstance(x, QComboBox) else x.value() for k, x in self.inputs.items() if k in ('r', 'mirror', 'side') or self.tool in ('ears', 'skull', 'fill', *retouch.RUBBED)}}; self.tool in ('drag', 'lock', 'fill', *retouch.RUBBED) or self.wait.start()

    # ----- the correction
    def _real(self, x, way=False): c, s = preview.place(self.item.kind, self.target); return np.asarray(x, float) * s + (0 if way else c)
    def _seen(self, x): c, s = preview.place(self.item.kind, self.target); return (np.asarray(x) - c) / s
    def made(self, **more):
        """The correction that the settings describe, or None if something is missing."""
        o, c = self.tool, self.inputs; r = dict(tool=o, **more)
        if 'mirror' in c and c['mirror'].isChecked(): r['mirror'] = True
        if 'r' in c: r['r'] = c['r'].value() / 100
        if 'v' in c: r['amount'] = c['v'].value()
        elif o in ('erase', 'undye', 'fill'): r['amount'] = 100.
        elif 0 in c: r['amount'] = [c[k].value() for k in range(3)]
        if 'off' in c and c['off'].isChecked(): r['off'] = True
        if 'side' in c: r['side'] = c['side'].currentData()
        if o in ('move', 'turn', 'size', 'volume', 'grow', 'spin'):
            if self.always or c['local'].isChecked():
                if self.spot is None: return None
                r['at'] = np.round(self.spot, 5).tolist()
            else: r.pop('r', None); r.pop('mirror', None)
            if not np.any(r['amount']): return None
        return r
    def try_out(self):
        if not self.target or not self.tool or not self.inputs: return
        new = self.made()
        if new != self.trial: self.trial = new; self.show_target()
        if new is None and (self.always if 'always' in self.__dict__ else False) and self.spot is None and self.tool in ('move', 'grow', 'spin'): self.l_view.setText(txt('Click the drawing in the result to set the centre.'))
    def apply(self):
        self.wait.stop(); new = self.made()
        if new is None: self.l_view.setText(txt('Click the result to set the centre, and change a value.')); return
        self.tool = None; self.add_fix(new)
    def add_fix(self, new): self.keep_fixes([*self.fixes(), new], retouch.TOOLS[new['tool']][0])
    def keep_fixes(self, l, what):
        e = dict(self.p.of(self.item)['edits']); e.pop(key_of(self.target), None)
        if l: e[key_of(self.target)] = l
        self.trial = None; self.record(what, edits=e, **self.with_target()); self.show_tools() if self.tool is None else None; self.show_target()
    def with_target(self):
        """The race that is changed gets checked: what is not checked does not go to the pack."""
        to, t = self.p.of(self.item)['to'], self.target
        if not t or t in to: return {}
        self.choices.tick(t); return dict(to=[*to, t])
    def copy_fixes(self):
        i, t = self.item, self.target; race = lambda x: x if i.kind == 'hair' else x[0]; e = dict(self.p.of(i)['edits']); to = [x for x in self.p.of(i)['to'] if x != t]
        for x in to: e[key_of(x)] = retouch.for_race(self.fixes(), race(t), race(x))
        self.record('Copy to the other checked ones', edits=e); self.l_view.setText(txt('Copied to: {names}. Check each one.', names=', '.join(i.name(x) for x in to)))

    # ----- mouse
    def clicked_at(self, id, v, P):
        if not self.target or not self.tool or self.tool in ('drag', 'ears', 'skull', *retouch.RUBBED): return
        if self.tool == 'fill': return self.fill_strand(id, P)
        self.spot = self._real(P)
        if self.tool == 'lock':
            if id == 'hair': self.add_fix(self.made(at=np.round(self.spot, 5).tolist()))
            return
        self.v2.point = np.array(P); self.v2.update()
        if 'local' in self.inputs: self.inputs['local'].setChecked(True)
        self.try_out()
    def fill_strand(self, id, P):
        if id != 'hair': return
        op, s = self.made(at=np.round(self._real(self._shown_at(P)), 5).tolist()), self._live()
        if s is not None:
            Q, _, touched = s.state; before, after = (np.concatenate(s.cloth.dyed(t, *s.colour, s.takes)) for t in (touched, (*touched, s.cloth.rubbed(Q, op))))
            if (before == after).all(): self.l_view.setText(txt('Nothing to change here: this strand is already like that, or it cannot take the second colour.')); return
        self.add_fix(op)
    def _live(self):
        """The hair as it is shown, to follow the mouse without waiting."""
        s = self.shape_shown
        return s if s is not None and not self.busy and isinstance(s, preview.Hairstyle) and s.b == self.target else None
    def _follow(self, op):
        s = self._live()
        if s is None: return
        P, kept, touched = s.state; new = s.strands(P, kept, [*touched, s.cloth.rubbed(P, op)]) if op['tool'] in dye.BRUSHES else s.strands(*s.cloth.moved(P, op, kept), touched); self.v2.display(l := [x for x in self.v2.render_items if x.name != 'hair'] + new, [x.name for x in l])
    def pull(self, grabbing, way, last):
        if self.tool != 'drag' or not self.target or 'r' not in self.inputs: return
        way = self._real(way, True); op = self.made(at=np.round(self._real(grabbing[2]), 5).tolist(), amount=np.round(way, 6).tolist())
        if last:
            if np.linalg.norm(way) > 1e-4: self.add_fix(op)
            return
        if self.on_skin(): self.v2.point = grabbing[2] + self._seen(way + self._seen_origin()); self.v2.update()
        else: self._follow(op)
    def _seen_origin(self): return preview.place(self.item.kind, self.target)[0]
    def _shown_at(self, P):
        """Point of the hair that is seen where the mouse met P: the empty parts of the strands in front do not count."""
        d = -self.v2.camera().rot()[2]; start = P; items = self.v2.render_items
        for _ in range(12):       # as many strands as it may go through
            l = [(*r, i) for i in items if len(i.T) and (r := renderer.hit_test(i.P, i.T, start - d * 1e-6, d))]
            if not l: break
            _, k, Q, i = min(l, key=lambda r: r[0])
            if i.name != 'hair': break
            if i.texture is None: return Q
            a, b, c = i.P[i.T[k]]; n = np.cross(b - a, c - a); y, z = np.cross(Q - a, c - a) @ n / (n @ n), np.cross(b - a, Q - a) @ n / (n @ n); u, v = np.array([1 - y - z, y, z]) @ i.UV[i.T[k]] % 1; A = i.texture.colour[..., 3]
            if A[int(v * A.shape[0]) % A.shape[0], int(u * A.shape[1]) % A.shape[1]] >= 128: return Q
            start = Q + d * 2e-6
        return P
    def rub(self, spot, last):
        if self.tool not in retouch.RUBBED or not self.target or 'r' not in self.inputs: self.stroke = None; return
        if last:
            l, self.stroke = self.stroke, None
            if l: self.add_fix(self.made(path=l))
            return
        x = np.round(self._real(self._shown_at(spot[2]) if self.tool == 'undye' else spot[2]), 5).tolist()
        if self.stroke is None: self.stroke = [x]
        elif np.linalg.norm(np.subtract(x, self.stroke[-1])) > .25 * self.inputs['r'].value() / 100: self.stroke.append(x)
        else: return
        if self.on_skin(): self.v2.point = np.array(spot[2]); self.v2.update()
        else: self._follow(self.made(path=self.stroke))


def key_of(t): return t if isinstance(t, str) else json.dumps(t, ensure_ascii=False)
def skin_shared(t): from . import skin; return skin.mirror(t[0])
