"""Styleweave window: what is particular to this program. The library comes from from_mod.py, the rest from window.py."""
from .window import *
from .from_mod import *
from . import dye, hair, preview, races, skin
from .project import Project
from .workshop import Choices, Workshop, key_of


def open_pack(f, member=None): return Project(f, member)


class MainWindow(Workshop, FromMod, Window):
    shape_shown = None       # what the right view was made from
    item = None       # what is worked on: hairstyle, makeup or tattoo
    target = None       # shown on the right view
    wanted = None       # preview asked for while another one was being prepared
    filling = False

    # ----- library
    def _home_buttons(self): return [make_button('Mods installed in Penumbra', self.show_installed)]
    def _build_home(self, w): super()._build_home(w); self.open_item.setText(txt('Open  →'))
    def show_installed(self):
        m = config.read_data().get('mods') or config.guess_folders()[0]
        if not m or not Path(m).is_dir(): return self.show_error(txt('Your Penumbra mod folder was not found. Choose it in the settings.'))
        self.library.setCurrentIndex(0); self.sections.button(0).setChecked(True)
        if self.keep_settings(last_folder=m): self.list_files()
    def list_files(self):
        """The packs of the folder, and the mods installed in it."""
        super().list_files(); root = Path(self.folder.text())
        try: found = [f for f in root.iterdir() if f.is_dir() and (f / 'meta.json').is_file()]
        except OSError: found = []
        if not found: return
        key = (lambda f: -(f / 'meta.json').stat().st_mtime, lambda f: f.name.casefold(), lambda f: f.name.casefold())[self.order.currentIndex()]
        for f in sorted(found, key=key): i = QListWidgetItem(f.name); i.setData(Qt.UserRole, str(f)); i.setToolTip(txt('Installed in Penumbra')); self.files.addItem(i)
        self.filter_files(self.filter.text())
    def run_setup(self):
        m, j = self.e_mods.text().strip(), self.e_game.text().strip()
        try: bodies.run_setup(m, j)
        except ValueError as e: return self.show_error(str(e))
        if self.keep_settings(mods=m, game_dir=j): self.show_home()
    def _build_choices(self, w): pass       # the mod opens at once: nothing to choose before
    def load_mod(self, f, member=None):
        if self.busy: return
        config.remember(last_folder=str(Path(f).parent)); self.run_job(lambda d: open_pack(f, member), self.show_outfit, 'Reading the mod')
    def dropEvent(self, e):
        f = next((u.toLocalFile() for u in e.mimeData().urls() if (Path(u.toLocalFile()) / 'meta.json').is_file()), None)
        QTimer.singleShot(0, lambda: self.load_mod(f)) if f else super().dropEvent(e)
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and self.pages.currentWidget() is self.p_home: e.acceptProposedAction()

    # ----- page of the mod
    def _build_outfit(self, w):
        self.sizes = []; self.cam = renderer.Camera((0, 0, 0), 1.); self.v1, self.v2 = self.viewer(txt('Original'), self.cam), self.viewer(txt('Result'), self.cam); [v.moved.connect(lambda: (self.v1.update(), self.v2.update())) for v in (self.v1, self.v2)]
        self.l_info = label('', 'ok'); self.l_info.hide(); self.toolbar = QProgressBar(); self.toolbar.setRange(0, 0); self.toolbar.setFixedHeight(6); self.toolbar.setTextVisible(False); quiet = self.toolbar.sizePolicy(); quiet.setRetainSizeWhenHidden(True); self.toolbar.setSizePolicy(quiet); self.toolbar.hide()
        self.contents = QListWidget(); self.contents.currentRowChanged.connect(self.choose_item); self.l_made = label('', 's')
        self.options = page(column(label('In this mod', 'q'), self.contents, label('Made for', 'eyebrow'), self.l_made, margin=14)); self.options.setObjectName('card'); self.options.setMinimumWidth(270); self.options.setMaximumWidth(360)
        self.c_version = QComboBox(); self.c_version.setAccessibleName(txt('Version shown')); self.c_version.setMaxVisibleItems(24); self.c_version.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); self.c_version.activated.connect(lambda _: self.show_target()); self.l_version = label('Version shown', folded=False)
        views = [make_button(n, lambda a=a: self.turn(a)) for n, a in (('Front', 0), ('Back', 180), ('Side', 90), ('Other side', -90))]; canvas = QSplitter(Qt.Horizontal); canvas.setChildrenCollapsible(False); canvas.addWidget(self.v1); canvas.addWidget(self.v2)
        line = row(self.l_version, self.c_version); line.setStretch(1, 1); self.l_view = label('', 's'); stage = page(column(row(*views, None), canvas, self.toolbar, line, self.l_view, gap=10)); stage.layout().setStretch(1, 1)
        self.t_targets = label('', 'q'); self.choices = Choices(); self.choices.changed.connect(self.checked); self.choices.pointed.connect(self.pointed); self.l_count = label('', 's', False); wide = QScrollArea(); wide.setWidgetResizable(True); wide.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded); wide.setWidget(self.choices); wide.setMinimumHeight(172); wide.setMaximumHeight(190)
        self.below = page(column(row(self.t_targets, label('Check what you want. Click a name to see it.', 's', False), None, self.l_count, make_button('Check all', lambda: self.check_all(True)), make_button('Uncheck all', lambda: self.check_all(False))), wide, margin=12)); self.below.setObjectName('card'); self.settings = QVBoxLayout(); self.settings.setSpacing(6); self.options.layout().insertLayout(2, self.settings); self._build_tools()
        self.b_undo, self.b_redo = make_button('Undo', self.undo), make_button('Redo', self.redo); self.project_name = label('', 'eyebrow', False); self.project_name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred); self.b_export = make_button(txt('Export PMP'), self.export_pack, True)
        self.footer = page(row(make_button(own.SAY['home'], self.leave), self.b_undo, self.b_redo, self.project_name, make_button('Help', self.help_text), self.b_export)); self.footer.layout().setStretch(3, 1); self.footer.layout().setContentsMargins(0, 0, 0, 0)
        self.timeline = QListWidget()
        self.timeline.setAccessibleName(txt('History'))
        self.timeline.setMaximumHeight(158)
        self.timeline.itemClicked.connect(self.restore_step)
        self.options.layout().addWidget(label('History', 'q'))
        self.options.layout().addWidget(self.timeline)
        split = QSplitter(Qt.Horizontal); split.setChildrenCollapsible(False); [split.addWidget(x) for x in (self.options, stage, self.bench)]; split.setStretchFactor(1, 1); split.setSizes([290, 680, 360])
        self.l_unsaved = label('', 'warn'); self.unsaved_bar = page(row(self.l_unsaved, make_button('Save again', self.save_project))); self.unsaved_bar.layout().setStretch(0, 1); self.unsaved_bar.layout().setContentsMargins(0, 0, 0, 0); self.unsaved_bar.hide()
        w.setLayout(column(self.footer, self.unsaved_bar, split, self.below, self.l_info, margin=14, gap=10)); w.layout().setStretch(2, 1)
    # no animation, no tool: what the shared window does with them is empty
    def to_rest(self): pass
    def forget_moves(self): pass
    def follow_skin(self): pass
    def set_busy(self, v): self.busy = v; self.timeline.setEnabled(not v); self.toolbar.setVisible(v); self.footer.setEnabled(not v)
    def say(self, t): self.l_info.setText(t); self.l_info.setVisible(bool(t))
    def turn(self, a): self.cam.yaw, self.cam.pitch, self.cam.cam_height = a, 0., 1.; self.cam.centre = np.zeros(3); self.cam.whole = .8; self.v1.update(); self.v2.update()

    def show_outfit(self, p, message=None):
        self.displayed_steps = None
        self.p = p; self.item = self.target = self.wanted = self.tool = self.trial = self.spot = self.shape_shown = None; self.shown = {}; self.shapes = {}; self.setWindowTitle(NAME + ' · ' + p.pack.title); self.project_name.setText(self.fontMetrics().elidedText(p.pack.title, Qt.ElideRight, 330)); self.project_name.setToolTip(p.pack.title); [v.display([], []) for v in (self.v1, self.v2)]; self.turn(0); self.go_to(self.p_outfit)
        self.contents.blockSignals(True); self.contents.clear(); [self.contents.addItem(i.title()) for i in p.items]; self.contents.setCurrentRow(0); self.contents.blockSignals(False); notes = []
        if p.missing: notes.append(txt('This mod also has a tattoo for a body that is not in your Penumbra folder: {bodies}.', bodies=', '.join(p.missing)))
        if p.pack.found['paint']: notes.append(txt('Its face paints already work for every race: they are kept as they are.'))
        self.say('\n'.join(notes)); self.choose_item(0); self.save_project()
    def choose_item(self, n):
        if self.p and 0 <= n < len(self.p.items): self.item = self.p.items[n]; self.tool = self.trial = self.spot = None; self.target = next(iter(self.item.every()), None) if self.item.kind == 'hair' else None; self.fill(); self.show_target()

    # ----- targets and settings
    def fill(self):
        """Lists and settings of the item, as the plan says."""
        p, i = self.p, self.item; o = p.of(i); chosen = set(o['to']); self.filling = True; at = self.target; names = [i.name(s) for s in i.sources]; self.l_made.setText('\n'.join(names[:18]) + ('\n…' if len(names) > 18 else '')); self.t_targets.setText(txt('Races') if i.kind == 'hair' else txt('Give this makeup to') if i.kind == 'makeup' else txt('Give this tattoo to')); self.choices.fill(i.targets, chosen, at)
        self.fill_settings(o); self.filling = False; self.count(); self.show_tools()
    def count(self):
        self.update_history()
        n = len(self.p.of(self.item)['to']); self.l_count.setText(txt('{n} chosen', n=n)); self.b_undo.setEnabled(self.p.pos > 0); self.b_redo.setEnabled(self.p.pos < len(self.p.edits)); self.b_export.setEnabled(bool(self.p.changes()))
        for k, i in enumerate(self.p.items): m = len(self.p.of(i)['to']); self.contents.item(k).setText(i.title() + (f'   ·   {m}' if m else ''))
    def record(self, what, **new): self.p.record(what, self.item, **new); self.displayed_steps = None; self.count(); self.save_project()
    def checked(self):
        """After a box was clicked: a group changes several lines, recorded once."""
        if self.filling or not self.p or not self.item: return
        to = self.choices.chosen(); before = self.p.of(self.item)['to']
        if to != before:
            self.record('Choice', to=to); new = [t for t in to if t not in before]
            if new and (len(new) == 1 or self.target not in to): self.choices.point(new[0])
            elif not self.tool: self.show_tools()
    def check_all(self, on): self.choices.check(list(self.choices.boxes), on)
    def point(self, t): self.choices.point(t)
    def pointed(self, t):
        if t != self.target: self.target = t; self.tool = self.trial = self.spot = None; self.show_tools(); self.show_target()

    def fill_settings(self, o):
        empty(self.settings); i = self.item; line = lambda t, x: self.settings.addLayout(self._line(t, x))
        if len(i.sources) > 1:
            c = QComboBox(); c.addItem(txt('The closest one'), None); [c.addItem(i.name(s), [s]) for s in i.sources]; c.setCurrentIndex(0 if o['from'] is None else 1 + i.sources.index(o['from'])); c.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); c.activated.connect(lambda _, c=c: self.change('Source', **{'from': c.currentData()[0] if c.currentData() else None})); line('Taken from', c)
        if i.kind == 'hair':
            c = QComboBox(); c.setMaxVisibleItems(20); c.addItem(txt('Keep number {n}', n=i.number), None); taken = set(self.p.pack.found['hair']) | {self.p.of(x).get('number') for x in self.p.items if x is not i}; [c.addItem(txt('Hairstyle {n}', n=n), n) for n in self.numbers() if n not in taken]; k = c.findData(o['number']) if o['number'] else 0; c.setCurrentIndex(max(k, 0)); c.setToolTip(txt('Two mods that replace the same hairstyle cannot be worn together: move one of them to another number.')); c.activated.connect(lambda _, c=c: self.change('Number', number=c.currentData())); line('Replaces', c); self._slider('Length', 'length', o['length'], 50, 150)
            c = QComboBox(); c.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); [c.addItem(txt('As in the mod') if k == 'strands' else txt(t), k) for k, t in dye.MODES]; c.setCurrentIndex(max(c.findData(o['colour']), 0)); c.setToolTip(txt('In the game, this is the colour of the highlights of your character. They must be switched on.')); c.activated.connect(lambda _, c=c: self.change('Second colour', colour=c.currentData())); line('Second colour', c)
            b = QCheckBox(txt('Invert the second colour')); b.setToolTip(txt('The second colour goes where it was not.')); b.setChecked(o['swap']); b.toggled.connect(lambda v: self.change('Invert the second colour', swap=v)); self.settings.addWidget(b)
            if set(i.sources) & set(hair.CATS): b = QCheckBox(txt('Remove the Miqo’te ears')); b.setToolTip(txt('Their ears are part of the hairstyle. The Miqo’te always keep them.')); b.setChecked(o['no_ears']); b.setEnabled(o['from'] is None or o['from'] in hair.CATS); b.toggled.connect(lambda v: self.change('Ears', no_ears=v)); self.settings.addWidget(b)
        else:
            self._slider('Strength', 'strength', o['strength'], 10, 100); b = QCheckBox(txt('All the skin of the mod')); b.setToolTip(txt('Otherwise only what is drawn on the skin is taken.')); b.setChecked(o['whole']); b.toggled.connect(lambda v: self.change('Skin', whole=v)); self.settings.addWidget(b)
        if i.two_sides(self.p.pack):
            c = QComboBox(); c.addItem(txt('Left'), 1); c.addItem(txt('Right'), -1); c.setCurrentIndex(c.findData(o['side'])); c.setToolTip(txt('The Vanilla skin is the same on both sides: a tattoo made for one side appears on both.') if i.kind == 'tattoo' else txt('The faces of the game are the same on both sides: this makeup, different on each side, keeps only one.')); c.activated.connect(lambda _, c=c: self.change('Side', side=c.currentData())); line('Side kept (Vanilla)' if i.kind == 'tattoo' else 'Side kept', c)
    def _line(self, t, x): l = label(t, folded=True); l.setMinimumWidth(80); r = row(l, x); r.setStretch(1, 1); return r
    def _slider(self, title, key, value, low, high):
        s = QSlider(Qt.Horizontal); s.setRange(low, high); s.setValue(round(value * 100)); s.setAccessibleName(txt(title)); n = label(f'{round(value * 100)} %', folded=False); n.setMinimumWidth(48); s.valueChanged.connect(lambda v: n.setText(f'{v} %')); wait = QTimer(s); wait.setSingleShot(True); wait.setInterval(350); s.valueChanged.connect(lambda _: wait.start()); wait.timeout.connect(lambda: self.change(title, **{key: s.value() / 100})); r = self._line(title, s); r.addWidget(n); self.settings.addLayout(r)
    def numbers(self):
        """Hairstyles of the game that every race of this one can wear, from the same family of numbers."""
        n = self.item.number; family = next((r for r in (range(101, 116), range(116, 201)) if n in r), range(1, 101) if n < 101 else range(201, 400)); return [k for k in family if k != n and all(races.exists(hair.key(r, k)) for r in self.item.sources)]
    def change(self, what, **new):
        o = self.p.of(self.item)
        if any(o[k] != v for k, v in new.items()):
            self.record(what, **new, **(self.with_target() if {'colour', 'swap'} & set(new) and not o['to'] else {}))
            if what == 'Source': QTimer.singleShot(0, self.refill)       # the box of the ears depends on it
            self.show_target()
    def refill(self):
        if self.p and self.item: self.fill()

    # ----- previews
    def show_target(self):
        """Prepare both views in the background. A new request replaces the one that waits."""
        if not self.p or not self.item: return
        p, i, t = self.p, self.item, self.target; a = p.source(i, t) if t else p.of(i)['from'] or i.sources[0]; a = tuple(a) if isinstance(a, list) else a; l = p.versions(i, a); at = self.c_version.currentIndex() if getattr(self, 'version_of', None) == (id(p), i.key) else 0; at = at if 0 <= at < len(l) else 0; self.version_of = id(p), i.key
        self.c_version.clear(); [self.c_version.addItem(n) for n, _ in l]; self.c_version.setCurrentIndex(at); [x.setVisible(len(l) > 1) for x in (self.c_version, self.l_version)]; self.v1.heading = f"{txt('Original')} · {i.name(a)}"; self.v2.heading = f"{txt('Result')} · {i.name(t)}" if t else txt('Click a line on the right')
        if not l: return
        o = p.of(i); ask = i, a, t, l[at][1], json.dumps({k: v for k, v in o.items() if k not in ('to', 'from', 'number', 'edits')}), json.dumps([*self.fixes(), *([self.trial] if self.trial else [])] if t else [])
        if self.busy: self.wanted = ask; return
        self.prepare(ask)
    def prepare(self, ask):
        p = self.p; i, a, t, file, settings, ops = ask; self.wanted = None; keys = (i.key, a, a, file, json.loads(settings).get('side') if i.kind == 'makeup' else None, '[]'), t and (i.key, a, t, file, settings, ops)
        if all(not k or k in self.shown and (k == keys[0] or k[:5] in self.shapes) for k in keys): self._display(keys); self._said(i); return       # already known: at once
        def work(d):
            o = json.loads(settings); r = {}; shapes = {}
            for k in keys:
                if not k or k in self.shown and (k[5] == '[]' or k[:5] in self.shapes): continue
                b = k[2]; o_ = {} if k is keys[0] else o; s = self.shapes.get(k[:5])
                if s is None: s = preview.Hairstyle(p.pack, i.number, file, a, b, o_.get('length'), o_.get('no_ears', True), o_.get('colour', 'strands'), o_.get('swap', False)) if i.kind == 'hair' else preview.Face(p.pack, file, a, b, o_.get('whole', False), o_.get('strength', 1.), o['side']) if i.kind == 'makeup' else preview.Tattoo(p.pack, file, a, b, project.bodies(), **o_)
                r[k] = s.items(json.loads(k[5])), getattr(s, 'state', None); shapes[k[:5]] = s
            return r, shapes
        self.l_view.setText(txt('Preparing the preview. The first time with a body, it takes about fifteen seconds.') if i.kind == 'tattoo' else txt('Preparing the preview…'))
        def after(): self.wanted and self.p is p and self.prepare(self.wanted)
        def completed(r):
            if p is not self.p: return
            r, shapes = r; self.shown.update(r); self.shapes.update(shapes)
            while len(self.shapes) > 6: self.shapes.pop(next(iter(self.shapes)))
            while len(self.shown) > 24: self.shown.pop(next(iter(self.shown)))
            if not self.wanted: self._display(keys)
            self._said(i); after()
        def failed(m, d): self.v2.display([], []); self.l_view.setText(''); self.wanted = None; self.show_error(txt('This preview could not be made.') + '\n\n' + m, d)
        self.run_job(work, completed, failed=failed)
    def _said(self, i): self.l_view.setText(dict(hair=txt('The two colours of the hair are examples. The ears of the Viera and the horns are not shown.'), makeup=txt('The skin colour of your character is not shown.'), tattoo=txt('Shown on a dummy: the skin itself stays plain.'))[i.kind])
    def _display(self, keys):
        for v, k in zip((self.v1, self.v2), keys): x = self.shown[k][0] if k in self.shown else []; v.display(x, [q.name for q in x])
        s = self.shape_shown = self.shapes.get(keys[1][:5]) if keys[1] else None
        if s is not None and keys[1] in self.shown: s.state = self.shown[keys[1]][1]       # what the mouse starts from
        self.v2.point = None if self.spot is None or not self.target else self._seen(self.spot)
    def undo(self): self._step(self.p and self.p.undo)
    def redo(self): self._step(self.p and self.p.redo)
    def _step(self, f):
        if not self.p or self.pages.currentWidget() is not self.p_outfit or not f(): return
        op = self.p.edits[self.p.pos if f == self.p.undo else self.p.pos - 1]
        self.say(txt('Undone: {change}', change=tools.describe(op)) if f == self.p.undo else txt('Restored: {change}', change=tools.describe(op)))
        self.show_history_state()

    def update_history(self):
        p = self.p
        names = {part.key: part.title() for part in p.items}
        self.timeline.setEnabled(not self.busy)
        state = id(p), p.pos, len(p.edits), id(p.edits), tuple(names.items())
        if getattr(self, 'displayed_steps', None) == state:
            return
        self.displayed_steps = state
        self.timeline.clear()
        self.timeline.addItem(txt('Starting point'))
        for index, op in enumerate(p.edits, 1):
            title = tools.describe(op)
            item_name = names.get(op['item'])
            if item_name:
                title += ' · ' + item_name
            item = QListWidgetItem(f'{index}. {title}', self.timeline)
            item.setToolTip(title)
            if index > p.pos:
                item.setForeground(self.palette().color(QPalette.Disabled, QPalette.Text))
        self.timeline.setCurrentRow(p.pos)
        self.b_undo.setToolTip(self.timeline.item(p.pos).text() if p.pos else '')
        following = self.timeline.item(p.pos + 1)
        self.b_redo.setToolTip(following.text() if following else '')

    def restore_step(self, item):
        if self.busy or not self.p: return
        target = self.timeline.row(item)
        self.seek_history(target)

    def seek_history(self, target):
        if self.busy or target < 0 or target == self.p.pos:
            self.timeline.setCurrentRow(self.p.pos)
            return
        step = self.p.undo if target < self.p.pos else self.p.redo
        while self.p.pos != target and step():
            pass
        self.show_history_state()

    def show_history_state(self):
        e = self.p.edits[min(self.p.pos, len(self.p.edits) - 1)]; k = next((k for k, i in enumerate(self.p.items) if i.key == e['item']), 0)
        self.wait.stop()
        self.trial = None
        if self.p.items[k] is not self.item:
            self.contents.setCurrentRow(k)
            self.save_project()
            return
        self.fill()
        self.show_target()
        self.save_project()
    def leave(self):
        if not self.save_or_leave(True): return
        self.wanted = None; self.sections.button(0).setChecked(True); self.library.setCurrentIndex(0); self.show_home()

    # ----- pack
    def usual_folder(self): f = Path(self.p.pack_path); return Path.home() if f.is_dir() else f.parent
    def write_data(self, f):
        config.remember(outputs=str(Path(f).parent)); p = self.p
        def completed(r):
            saved = self.save_project(quiet=True); self.go_to(self.p_outfit); b = QMessageBox(QMessageBox.Information, txt('Pack created'), txt(own.SAY['created'], pack=escape(Path(r).name)), parent=self); more = list(dict.fromkeys(p.notes))
            if not saved: more.append(txt('The pack is complete, but your project could not be saved.') + ' ' + self.unsaved)
            b.setInformativeText('\n\n'.join(more)); d = b.addButton(txt('Open the folder'), QMessageBox.ActionRole); b.addButton(txt('Close'), QMessageBox.AcceptRole); self.dialog = b; b.exec(); b.clickedButton() is d and QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(r).parent)))
        self.run_job(lambda d: p.export_pack(f, d), completed, 'Creating the pack', can_cancel=True)


def main(file_path=None, lang=None): return run(MainWindow, file_path, lang)
