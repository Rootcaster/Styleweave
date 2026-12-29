"""The window that every program shares: background work, saved projects, workshop, messages. What a program adds or replaces is in its own interface.py.

The methods grouped under “filled by each program” do nothing here, or the simplest thing."""
import struct
from .widgets import *
from . import pictures
from .movement import Movement


class Window(Movement, QMainWindow):
    update_read = Signal(object, bool)
    viewer = Viewer       # class of the 3D views
    def __init__(self):
        super().__init__(); self.setWindowTitle(NAME); self.resize(1320, 860); self.jobs = []; self.new_version = None; self.update_read.connect(self._update_read); self.p = None; self.busy = False; self.token = 0; self.tmp = None; self.sel = None; self.tool = None; self.hidden_items = set(); self.closing = False
        self.start(); self.pages = QStackedWidget(); self.setCentralWidget(self.pages); self.p_setup, self.p_home, self.p_choices, self.p_wait, self.p_outfit = [self._page(f) for f in (self._build_setup, self._build_home, self._build_choices, self._build_wait, self._build_outfit)]; self._build_more()
        for k, f in ((QKeySequence.Undo, self.undo), (QKeySequence.Redo, self.redo)): QShortcut(k, self, f)
        self.show_home() if bodies.ready() else self.go_to(self.p_setup)
    def _page(self, f): w = QWidget(); self.pages.addWidget(w); f(w); return w
    def go_to(self, w):
        self.pages.setCurrentWidget(w)
        if w is getattr(self, 'p_outfit', None): self.follow_skin(); self.follow_moves()       # they stop on the other pages: without this, the skin of an earlier correction would stay

    # ----- filled by each program
    def start(self): pass       # before the pages are built
    def _build_more(self): pass       # other pages
    def _setup_lines(self): return []       # between the settings and their buttons
    def _setup_buttons(self): return []
    def list_bodies(self): pass       # after the bodies have been read
    def fill_home(self): pass       # list of the home page
    def _build_sizes(self): raise NotImplementedError       # [(label, box of the sizes to show)]
    def size_names(self, p): raise NotImplementedError       # what each of these boxes offers
    def shape_name(self): raise NotImplementedError       # the shape shown
    def _build_side(self): raise NotImplementedError       # self.options, left of the outfit, and self.side_toggle, the button that shows it
    def fill_side(self): pass       # for the outfit that has just been opened
    def dressed(self, q): return pictures.dress(self.p.pack, self.p.choice, q)       # textures of a part
    def seen_faces(self, p): return p.T       # triangles that are not switched off or taken off
    def after_replay(self): pass       # the edits have been replayed
    def own_settings(self, o, l): pass       # settings of a tool that only this program has, added to l
    def body_name(self): return self.p.body_name()       # in the name of the pack
    def usual_folder(self): f = Path(self.p.pack_path); return Path(config.read_data().get('outputs') or Path.home()) if f.is_dir() else f.parent       # for the first pack
    def open_file(self, f):
        """File given when the program was started."""
        if f.suffix == '.json' and f.parent == config.PROJECTS.resolve(): self.open_project(f)
    # The skin that follows the fabric, for the programs in which it is long to compute: see to_bodies.py.
    skin_job = computed = stroke = None       # computation under way; outfit and shape of self.X
    def _skin_line(self): return []
    def _skin(self): c = self.p.T.target(self.shape_name())[0]; return c['P'], c['T']
    def follow_skin(self): pass
    def skin_rests(self): return False       # True: more changes are about to come
    def stop_skin(self): return self.stop_moves()       # one at a time: the skin, or what the bones carry
    def after_skin(self, f):
        """The same work, once what runs behind the window has stopped."""
        t = self.stop_skin(); return (lambda d: (t.wait(), f(d))[1]) if t else f

    def language_menu(self):
        c = QComboBox(); [c.addItem(n, k) for k, n in LANGUAGES.items()]; c.setCurrentIndex(c.findData(language.code())); c.setAccessibleName('Language'); c.activated.connect(lambda _: self.change_language(c.currentData())); return c
    def change_language(self, l):
        if l == language.code(): return
        if not self.save_or_leave():
            for c in self.findChildren(QComboBox):
                if c.accessibleName() == 'Language': c.setCurrentIndex(c.findData(language.code()))
            return
        kept = self.pages.currentWidget() is self.p_outfit and getattr(self.p, 'file_path', None)
        t = self.stop_skin(); t and t.wait(); self.skin_job = self.move_job = None; self.unsaved = None
        config.remember(language=l)
        language.choose(l); translate_qt(QApplication.instance()); n = type(self)(); n.new_version = self.new_version; n.setGeometry(self.geometry()); n.show(); QApplication.instance().main_window = n; self.close(); self.deleteLater()
        if kept and Path(kept).is_file(): QTimer.singleShot(0, lambda: n.open_project(kept))

    # ----- background work
    def run_job(self, f, completed, wait_page=None, failed=None, can_cancel=False, estimate=None):
        if wait_page: self.before = self.pages.currentWidget(); self.l_wait.setText(txt('Converting') if estimate else txt(wait_page)); self.l_det.setText(''); self.go_to(self.p_wait)
        if wait_page:
            self.wait_start = time.monotonic()
            self.time_key, initial = estimate or (wait_page, None)
            self.durations = config.read_data().get('durations', {})
            self.forecast = Estimate(self.durations.get(self.time_key, []), initial)
            self.wait_bar.setRange(0, 0)
            self.wait_timer.start()
        self.set_busy(True); t = Job(self.after_skin(f), can_cancel); self.jobs.append(t); t.said.connect(self.l_det.setText); self.b_cancel.setVisible(can_cancel); self.b_cancel.setEnabled(True)
        if wait_page:
            self.wait_job = t
            t.fraction = 0.
            self.update_time()
        def ok(r):
            if self._finished(t): return
            if t.can_cancel and t.cancelled:
                if wait_page: self.go_to(self.before)
                return
            try:
                if wait_page:
                    samples = self.durations.setdefault(self.time_key, [])
                    samples.append(round(time.monotonic() - self.wait_start, 2))
                    del samples[:-7]
                    config.remember(durations=self.durations)
                completed(r)
            except Exception:
                if wait_page: self.go_to(self.before)
                self.show_error(txt('An unexpected problem occurred.'), traceback.format_exc())
        def halted():
            if not self._finished(t): self.go_to(self.before)
        def ko(m, d):
            if self._finished(t): return
            if wait_page: self.go_to(self.before)
            (failed or self.show_error)(m, d)
        t.completed.connect(ok); t.failed.connect(ko); t.stopped.connect(halted); self._guard = getattr(self, '_guard', [])[-6:] + [t]; t.start()
    def _finished(self, t):
        """Common end of a job. True if the window was waiting for it to close."""
        self.wait_timer.stop()
        self.set_busy(False); self.jobs.remove(t) if t in self.jobs else None
        if self.closing: self.save_project(quiet=True); self.close()
        return self.closing
    def cancel(self):
        self.b_cancel.setEnabled(False); self.l_det.setText(txt('Stopping…'))
        for t in self.jobs: t.cancelled = True
    def set_busy(self, v): self.busy = v; self.c_move.setEnabled(not v); [c.setEnabled(not v) for _, c in self.sizes]; self.b_references.setEnabled(not v); self.b_textures.setEnabled(not v); self.toolbar.setVisible(v); self.timeline.setEnabled(not v); self.options.setEnabled(not v); self.advanced.setEnabled(not v); self.footer.setEnabled(not v)
    def show_error(self, m, d=''):
        b = QMessageBox(QMessageBox.Warning, NAME, m, parent=self)
        if d:
            b.setDetailedText(d)
        self.dialog = b
        b.exec()
    def keep_settings(self, **kw):
        """Settings chosen by the user. True if they were written."""
        try: config.write_data(**kw); return True
        except OSError as e: self.show_error(txt('Your settings could not be saved.') + '\n\n' + reason(e)); return False

    def closeEvent(self, e):
        if self.stop_skin() or any(t.isRunning() for t in self.jobs):       # close by itself as soon as the work is finished or stopped
            self.closing = True; self.cancel(); self.l_info.setText(txt('{name} will close as soon as this step is finished.', name=NAME)); self.l_det.setText(txt('{name} will close as soon as this step is finished.', name=NAME)); e.ignore(); return
        if not self.save_or_leave(): self.closing = False; self.l_info.setText(''); self.follow_skin(); e.ignore(); return
        loader = getattr(self, 'clip_loader', None)
        if loader is not None:
            loader.requestInterruption()
            loader.wait()
        self.to_rest(); e.accept()

    def update_time(self):
        elapsed = time.monotonic() - self.wait_start
        fraction = self.wait_job.fraction
        self.elapsed.setText(txt('Elapsed time  ') + duration(elapsed))
        self.eta.setText(self.forecast.update(elapsed, fraction, time.time()))
        if fraction:
            self.wait_bar.setRange(0, 100)
            self.wait_bar.setValue(min(99, round(fraction * 100)))

    def _build_wait(self, w):
        self.elapsed = label('', 's')
        self.elapsed.setAlignment(Qt.AlignCenter)
        self.eta = label('', 'q')
        self.eta.setAlignment(Qt.AlignCenter)
        self.wait_timer = QTimer(self)
        self.wait_timer.setInterval(1000)
        self.wait_timer.timeout.connect(self.update_time)
        self.b_cancel = make_button('Cancel', self.cancel); self.wait_bar = b = QProgressBar(); b.setRange(0, 0); b.setFixedSize(400,10); b.setTextVisible(False); self.l_wait, self.l_det = label('', 'q'), label('', 's'); [x.setAlignment(Qt.AlignCenter) for x in (self.l_wait, self.l_det)]; w.setLayout(column(None, self.l_wait, row(None, b, None), self.l_det, self.eta, self.elapsed, row(None, self.b_cancel, None), None, margin=60, gap=18))

    # ----- setup
    def _build_setup(self, w):
        m, j = config.guess_folders(); self.e_mods, self.e_game = QLineEdit(m), QLineEdit(j)
        def ch(e, t): return row(e, make_button('Browse…', lambda: (d := QFileDialog.getExistingDirectory(self, txt(t), e.text())) and e.setText(d)))
        w.setLayout(column(row(make_button(own.SAY['home'], self.show_home) if bodies.ready() else None, None, self.language_menu()), None, label(txt('{name}   /   Settings', name=NAME), 't'), label(own.SAY['setup'], 's'), label(own.SAY['mods_folder']), ch(self.e_mods, 'Penumbra mod folder'), label('<b>Game folder</b> (the one that contains “game”)'), ch(self.e_game, 'Final Fantasy XIV folder'), self._build_updates(), *self._setup_lines(), row(*self._setup_buttons(), None, make_button(own.SAY['read_bodies'], self.run_setup, True)), None, margin=80, gap=14)); self.list_bodies()
    def run_setup(self):
        m, j = self.e_mods.text().strip(), self.e_game.text().strip()
        if self.keep_settings(mods=m, game_dir=j): self.run_job(lambda d: bodies.run_setup(m, j, d), lambda r: (self.list_bodies(), self.show_home()), 'Reading the installed bodies')

    # ----- saved projects
    def show_home(self):
        self.fill_home()
        self.setWindowTitle(NAME)
        empty(self.recent); fs = sorted(config.PROJECTS.glob('*.json'), key=lambda f: -f.stat().st_mtime)[:30] if config.PROJECTS.exists() else []; self.t_rec.setText(txt(own.SAY.get('no_projects', 'Your projects will appear here after your first conversion.')) if not fs else txt(own.SAY.get('resume', 'Resume a conversion')))
        for f in fs:
            try: d = json.loads(f.read_text(encoding='utf-8'))
            except ValueError: continue
            c = QFrame(); c.setObjectName('c'); n = len(d['edits']); packs = project.created_packs(d); name = d.get('name') or d['title']
            packs_text = txt('{n} pack created' if len(d['exports']) < 2 else '{n} packs created', n=len(d['exports'])) if d.get('exports') else txt('no pack yet')
            words = column(label(f'<b>{escape(name)}</b>'), label(' · '.join((d['date'], txt(own.SAY.get('edit', '{n} correction') if n < 2 else own.SAY.get('edits', '{n} corrections'), n=n), packs_text)), 's'), gap=2)
            first = row(words, make_button('I saw a problem in game' if d.get('exports') else 'Continue', lambda f=f: self.open_project(f))); first.setStretch(0, 1)
            others = [make_button('Duplicate', lambda f=f, t=name: self.duplicate_outfit(f, t), help_text='To try other corrections without changing this project.'), make_button('Remove from the list', lambda f=f, t=name: self.remove_outfit(f, t), help_text='Your files are not touched.')]
            if packs: others.append(make_button(own.SAY['delete_pack'], lambda f=f, l=packs: self.delete_packs(f, l), help_text=own.SAY['delete_hint']))
            c.setLayout(column(first, row(*others, None), margin=12, gap=8)); self.recent.addWidget(c)
        self.recent.addStretch(1); self.go_to(self.p_home); QTimer.singleShot(0, self.offer_update)
    def duplicate_outfit(self, f, title):
        """A second project with the same corrections. The packs already created stay with the first one."""
        t, ok = QInputDialog.getText(self, txt('Duplicate'), txt('Name of the copy:'), text=txt('{title} (copy)', title=title))
        if not ok: return
        try:
            d = json.loads(f.read_text(encoding='utf-8')); d.update(name=t.strip()[:80] or txt('{title} (copy)', title=title), exports=[], date=time.strftime('%Y-%m-%d %H:%M')); b = re.sub(r' \d+$', '', f.stem); n = 2
            while (g := f.with_name(f'{b} {n}.json')).exists(): n += 1
            config.write_whole(g, lambda o: o.write(json.dumps(d, ensure_ascii=False).encode()))
        except (OSError, ValueError) as e: return self.show_error(txt('This project could not be duplicated: {reason}', reason=e))
        self.show_home()
    def remove_outfit(self, f, title):
        b = QMessageBox(QMessageBox.Question, NAME, txt('Remove <b>{title}</b> from the list?', title=escape(title)), parent=self); b.setInformativeText(txt(own.SAY['removed'])); ok = b.addButton(txt('Remove'), QMessageBox.AcceptRole); b.addButton(txt('Cancel'), QMessageBox.RejectRole); self.dialog = b; b.exec()
        if b.clickedButton() is not ok: return
        try: project.forget(f)
        except OSError as e: return self.show_error(txt('This outfit could not be removed: {reason}', reason=e))
        if self.p and self.p.file_path == f: self.p = None       # otherwise it would be saved again
        self.show_home()
    def delete_packs(self, f, packs):
        """Move created packs to the trash, after the user has seen their names."""
        D = QDialog(self); D.setWindowTitle(NAME); D.setMinimumWidth(560); boxes = {g: QCheckBox(g.name.replace('&', '&&')) for g in packs}; go = make_button('Move to the trash', D.accept, True)
        for g, c in boxes.items(): c.setChecked(len(packs) == 1); c.setToolTip(str(g)); c.toggled.connect(lambda _: go.setEnabled(any(c.isChecked() for c in boxes.values())))
        go.setEnabled(len(packs) == 1); D.setLayout(column(label(txt('<b>Delete these packs created by {name}?</b>', name=NAME)), *boxes.values(), label(own.SAY['trash'], 's'), row(None, make_button('Cancel', D.reject), go), margin=20, gap=12)); self.dialog = D
        if D.exec() != QDialog.Accepted: return
        gone = []; kept = []
        for g, c in boxes.items():
            if c.isChecked(): (gone if QFile(str(g)).moveToTrash() else kept).append(g)
        if gone:
            try: project.forget_packs(f, gone)
            except (OSError, ValueError): pass
            if self.p and self.p.file_path == f: self.p.exports = [e for e in self.p.exports if Path(e) not in gone]
        self.show_home()
        if kept: self.show_error(txt('These packs could not be moved to the trash, so they are still there: {items_list}', items_list=', '.join(str(g) for g in kept)))
    def open_project(self, f): self.run_job(lambda d: project.Project.open_project(f, d), self.show_outfit, 'Reopening your outfit', can_cancel=True)

    # ----- outfit
    def _build_outfit(self, w):
        self.cam = renderer.Camera((0, own.VIEW[0], 0), own.VIEW[1]); self.v1, self.v2 = self.viewer(txt('Original'), self.cam, own.VIEW[2]), self.viewer(txt('Your outfit'), self.cam); [v.moved.connect(lambda: (self.v1.update(), self.v2.update())) for v in (self.v1, self.v2)]; self.v2.spot_clicked.connect(self.on_click); self.v2.pulled.connect(self.drag_fabric); self.v2.rubbed.connect(self.rub_fabric); self.stroke = None
        self.l_info = label('', 'ok'); self.toolbar = QProgressBar(); self.toolbar.setRange(0, 0); self.toolbar.setFixedHeight(6); self.toolbar.setTextVisible(False); self.sizes = self._build_sizes()
        for _, c in self.sizes: c.currentTextChanged.connect(lambda f: self.p and f and self.change_size())
        views = [make_button(n, lambda a=a: self.turn(a)) for n, a in (('Front', 0), ('Back', 180), ('Side', 90), ('Other side', -90))]
        self.pan = QVBoxLayout(); self.pan.setSpacing(10); self.panel = QScrollArea(); self.panel.setWidgetResizable(True); self.panel.setWidget(page(self.pan)); self.panel.setMinimumWidth(340); self.panel.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.b_undo, self.b_redo = make_button('Undo', self.undo), make_button('Redo', self.redo)
        self.b_references = make_button('Colour codes', lambda: self.show_textures(False), help_text='One plain colour per part, to tell them apart.'); self.b_textures = make_button('Textures', lambda: self.show_textures(True), help_text=own.SAY['textures']); [b.setCheckable(True) for b in (self.b_references, self.b_textures)]
        self.compare_box = QCheckBox(txt('Compare'))
        self.compare_box.setChecked(True)
        self.compare_box.toggled.connect(self.v1.setVisible)
        self._build_side()
        self.head = column()
        self.tool_actions = column()
        self.search = QLineEdit()
        self.search.setPlaceholderText(txt('Find a tool…'))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_tools)
        self.advanced = page(column(page(self.head), self.search, self.panel, page(self.tool_actions), margin=8))
        self.advanced.layout().setStretch(2, 1)
        self.panel.setMinimumWidth(300)
        self.pan.setContentsMargins(0, 0, 4, 0)
        self.advanced.setMinimumWidth(360)
        self.advanced.setMaximumWidth(660)
        self.advanced.layout().insertWidget(0,label('Workshop','q'))
        self.project_name = label('', 'eyebrow', False)
        self.project_name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.footer = page(row(make_button(own.SAY['home'], self.leave), self.side_toggle, self.b_undo, self.b_redo, self.project_name,
            *(x for pair in self.sizes for x in pair),make_button('Help',self.help_text),make_button(txt('Export PMP'),self.export_pack,True)))
        self.footer.layout().setStretch(4,1)       # the title of the outfit takes the free space
        self.footer.layout().setContentsMargins(0,0,0,0)
        canvas = QSplitter(Qt.Horizontal)
        canvas.setChildrenCollapsible(False)
        canvas.addWidget(self.v1)
        canvas.addWidget(self.v2)
        stage = page(column(row(*views, None, self.compare_box), canvas, self._movement_line(),
            row(self.b_references,self.b_textures,None,*self._skin_line(),make_button(txt('Recenter'),lambda: self.turn(0))), gap=10))
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        self.timeline = QListWidget()
        self.timeline.setMaximumHeight(158)
        self.timeline.setAccessibleName(txt('History'))
        self.timeline.itemClicked.connect(self.restore_step)
        self.timeline.setEnabled(False)
        self.options.layout().addWidget(label('History', 'q'))
        self.options.layout().addWidget(self.timeline)
        split.addWidget(self.options)
        split.addWidget(stage)
        split.addWidget(self.advanced)
        split.setStretchFactor(1,1)
        split.setSizes([265,845,410])
        self.editor_split = split
        self.l_unsaved = label('', 'warn'); self.unsaved_bar = page(row(self.l_unsaved, make_button('Save again', self.save_project))); self.unsaved_bar.layout().setStretch(0, 1); self.unsaved_bar.layout().setContentsMargins(0, 0, 0, 0); self.unsaved_bar.hide()
        self.side_toggle.setChecked(True)
        w.setLayout(column(self.footer, self.unsaved_bar, split, self.toolbar, self.l_info, margin=14,gap=10))
        w.layout().setStretch(2,1)

    def show_outfit(self, p, message=None):
        self.forget_moves()
        self.displayed_steps = None
        self.search.clear()
        self.panel.verticalScrollBar().setValue(0)
        self.p = p; self.sel = None; self.textured = False; self.b_references.setChecked(True); self.b_textures.setChecked(False); self.tool = None; self.tmp = None; self.hidden_items = set(); self.v2.point = None; self.v2.brush = None; self.setWindowTitle(NAME + ' · ' + p.pack.title)
        for (l, c), names in zip(self.sizes, self.size_names(p)): c.blockSignals(True); c.clear(); c.addItems(menu_order(names)); c.setVisible(len(names) > 1); l.setVisible(len(names) > 1); c.blockSignals(False)
        self.project_name.setText(self.fontMetrics().elidedText(p.name or p.pack.title, Qt.ElideRight, 230))
        self.project_name.setToolTip(p.name or p.pack.title)
        self.fill_side()
        self.panel.show()
        self.l_info.setText(txt(own.SAY['start']))
        self.turn(0)
        self.go_to(self.p_outfit)
        try:
            self.warm_clips()
        except (OSError, ValueError, KeyError, IndexError, StopIteration, struct.error):
            # An unavailable game folder should still allow editing at rest.
            pass
        self.refresh()
        self.save_project()
    def show_textures(self, on):
        p = self.p; self.b_references.setChecked(not on); self.b_textures.setChecked(on)
        def ready(r):
            if p is not self.p: return
            self.textured = on; self.b_references.setChecked(not on); self.b_textures.setChecked(on); self.draw(); lost = [p.part_names[q.id] for q in p.T.part_list if on and q.texture is None]
            if lost: self.l_info.setText(txt('Textures not found, shown in grey: {items_list}', items_list=', '.join(lost)))
        def load(d):
            for q in p.T.part_list:
                if not hasattr(q, 'texture'): q.texture = self.dressed(q)
        def failed(m, d): self.show_textures(False); self.show_error(m, d)
        if on and any(not hasattr(q, 'texture') for q in p.T.part_list): self.run_job(load, ready, failed=failed)
        else: ready(None)
    def turn(self, a): self.cam.yaw, self.cam.pitch, self.cam.cam_height = a, 0., own.VIEW[1]; self.cam.centre = np.array([0, own.VIEW[0], 0]); self.v1.update(); self.v2.update()
    def leave(self):
        if not self.save_or_leave(True): return
        if hasattr(self, "timer"): self.timer.stop()
        self.forget_moves()
        self.tmp = self.tool = None
        self.sections.button(0).setChecked(True)
        self.library.setCurrentIndex(0)
        self.show_home()
    unsaved = ''       # why the last changes are not on the disk       # why the last changes are not on the disk
    def save_project(self, quiet=False):
        """Write the project. True if it is on the disk. Otherwise the outfit page says so until it is; the first time, a message too, unless quiet."""
        why = ''
        try: self.p and self.p.save_project()
        except (OSError, ValueError) as e: why = reason(e)
        first = why and not self.unsaved; self.unsaved = why; self.l_unsaved.setText(why and txt('Your changes are not saved.') + ' ' + why); self.unsaved_bar.setVisible(bool(why))
        if first and not quiet: QTimer.singleShot(0, lambda: self.unsaved and self.show_error(txt('Your changes could not be saved.') + '\n\n' + self.unsaved + '\n\n' + txt('Nothing is lost as long as this window stays open. Once the problem is solved, click “Save again”.')))       # once the outfit is drawn
        return not why
    def save_or_leave(self, again=False):
        """Before leaving an outfit. False: the user stays. again: write it even if the last time went well."""
        while self.p and (again or self.unsaved) and not self.save_project(quiet=True):
            b = QMessageBox(QMessageBox.Warning, self.windowTitle(), txt('Your changes could not be saved.') + '\n\n' + self.unsaved, parent=self); b.setInformativeText(txt('If you leave now, the changes made since the last save are lost.')); retry = b.addButton(txt('Save again'), QMessageBox.AcceptRole); out = b.addButton(txt('Leave without saving'), QMessageBox.DestructiveRole); stay = b.addButton(txt('Stay here'), QMessageBox.RejectRole); b.setDefaultButton(retry); b.setEscapeButton(stay); self.dialog = b; b.exec()
            if b.clickedButton() is out: self.p = None; self.unsaved = ''; self.unsaved_bar.hide()
            elif b.clickedButton() is not retry: return False
        return True

    def change_size(self):
        self.refresh()

    def refresh(self):
        """Replay the current edits without running the retired diagnostic panel."""
        if self.moving is not None:
            self.resume = True
            self.resume_paused = self.seen_at is None
        self.to_rest(); self.stop_skin()
        p, f = self.p, self.shape_name(); self.token += 1; j = self.token
        def completed(r):
            if j != self.token or p is not self.p: return
            self.X = r
            current = self.refit_outfit(f, r)       # at once, for an animation under way; follow_moves() brings the weights of the pack
            self.ready = current and (p, f, r, current, p.edits[:p.pos])
            self.rough = bool(current) and p.edits[:p.pos] != self.binding_base[4]
            if current: self.exact = current[2]
            else: self.binding_base = None
            if self.sel and self.v2.point is not None:
                self.v2.point = self.X[self.sel[0]][self.sel[1]]
            self.tmp = None
            self.after_replay()
            resume = self.resume and self.c_move.currentData() is not None
            self.resume = False
            if not resume or not self.reuse_move():
                self.draw()
            self.mode(keep=True)
            self.save_project(); self.computed = p, f
            if resume and self.moving is None: self.start_moving()
            self.follow_skin()       # the skin takes several seconds: it follows, then what the bones carry
            self.move_wait.start()
        def replay(d): X = p.state(f); p.T.target(f); return X
        cached = p.cache.get((f, p.pos))
        if cached is not None and f in p.T.targets and not self.busy:
            completed(cached)
        else:
            self.run_job(replay, completed)
    def render_items(self, X, source=False, selected=None):
        T = self.p.T; r = []; cl = []; c = T.src_view if source else T.target(self.shape_name())[0]
        for i, p in enumerate(T.part_list):
            P = p.Y if source else X[p.id]; t = p.texture if self.textured else None; r.append(renderer.RenderItem(P, self.seen_faces(p), geo.normals_of(P, p.T, p.fabric.w), (.62, .62, .62) if self.textured else COLOURS[i % len(COLOURS)], None, 0. if p.id in self.hidden_items else 1., p.id == selected, p.double, p.UV if t else None, t)); cl.append(p.id)
        P, F = (c['P'], c['T']) if source else self._skin(); r.append(renderer.RenderItem(P, F, geo.normals_of(P, F, geo.weld_vertices(P)), SKIN)); return r, cl + ['skin']
    def draw(self):
        if not self.p: return
        self.update_history()
        if self.moving is not None:
            if self._is_ready(): self.b_undo.setEnabled(self.p.pos > 0); self.b_redo.setEnabled(self.p.pos < len(self.p.edits)); return self.draw_moving()
            self.to_rest()
        X = self.tmp or self.X
        self.v1.display(*self.render_items(X, True, selected=self.sel and self.sel[0]))
        self.v2.display(*self.render_items(X, selected=self.sel and self.sel[0]))
        self.b_undo.setEnabled(self.p.pos > 0); self.b_redo.setEnabled(self.p.pos < len(self.p.edits)); self.v2.update()
    def on_click(self, id, v, P):
        if self.busy: return
        P = self.at_rest(id, v, P)
        if id == 'skin':         # on the skin: the nearest part is most likely the one the skin pokes through
            b = min(((np.linalg.norm(self.X[p.id] - P, axis=1).min(), p.id) for p in self.p.T.part_list if p.id not in self.hidden_items), default=None)
            if not b or b[0] > .03: return
            id = b[1]; v = int(np.linalg.norm(self.X[id] - P, axis=1).argmin())
        self.tmp = None
        self.sel = (id, int(v)); self.v2.point = np.array(self.X[id][v]); self.draw(); self.mode(keep=True)

    # ----- side panel
    def mode(self, keep=False):
        if not keep: self.tool = None
        if hasattr(self, 'timer'):
            self.timer.stop()
            self.timer.deleteLater()
            del self.timer
        self.v2.brush = self.tool if self.sel and self.tool in ('brush', *RUB) else None; self.stroke = None
        empty(self.head)
        empty(self.tool_actions)
        self.search.hide()
        self.catalog = []
        empty(self.pan)
        if not self.p or not hasattr(self, 'X'): return
        self.card = None
        self.panel_generation = generation = getattr(self, "panel_generation", 0) + 1
        self._build_advanced()
        self.pan.addStretch(1)
        w = self.panel.widget()
        card = self.card
        [x.setVisible(True) for x in w.findChildren(QWidget, options=Qt.FindDirectChildrenOnly) if not x.testAttribute(Qt.WA_WState_ExplicitShowHide)]       # visible right away, otherwise the first picture is squashed
        def relayout():
            if generation != self.panel_generation: return
            self.pan.invalidate()
            self.pan.activate()
            w.adjustSize()
            self.panel.verticalScrollBar().setValue(0)
        relayout()
        QTimer.singleShot(0, self.panel, relayout)
    def do_edit(self, *ops):
        if self.busy: return
        if hasattr(self, "timer"): self.timer.stop()
        self.displayed_steps = None
        self.p.add_edit(*ops); self.l_info.setText(txt('Done: {edits}. Undo takes you back.', edits='; '.join(tools.describe(o, self.p.part_names) for o in ops))); self.tmp = None; self.refresh()
    def undo(self):
        if self.p and not self.busy and self.p.undo(): self.l_info.setText(txt('Undone: {change}', change=tools.describe(self.p.edits[self.p.pos], self.p.part_names))); self.refresh()
    def redo(self):
        if self.p and not self.busy and self.p.redo(): self.l_info.setText(txt('Restored: {change}', change=tools.describe(self.p.edits[self.p.pos-1], self.p.part_names))); self.refresh()

    # ----- workshop
    def _build_advanced(self):
        n = self.p.part_names
        T = self.p.T
        if not self.sel:
            self.head.addWidget(label('Choose a part', 'q'))
            self.head.addWidget(label('Click the outfit or select a part below.', 's'))
            g = QGridLayout()
            self.pan.addLayout(g)
            for i, p in enumerate(T.part_list):
                v = QCheckBox(); v.setChecked(p.id not in self.hidden_items); v.setToolTip(txt('Show this part')); v.setAccessibleName(txt('Show {component}', component=n[p.id])); v.toggled.connect(lambda on, id=p.id: ((self.hidden_items.discard if on else self.hidden_items.add)(id), self.draw())); pm = QPixmap(16, 16); pm.fill(QColor.fromRgbF(*COLOURS[i % len(COLOURS)])); b = make_button(n[p.id], lambda id=p.id: self.choose_part(id)); b.setIcon(QIcon(self.thumbnail(p, i))); b.setIconSize(QSize(38, 38)); b.setCheckable(True); b.setChecked(bool(self.sel and self.sel[0] == p.id)); b.setStyleSheet('text-align:left'); b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); g.addWidget(v, i, 0); g.addWidget(b, i, 1); g.setColumnStretch(1, 1)
            self.tool_actions.addLayout(row(make_button('Show all', self.show_all), self.history_button()))
            return

        parts = QComboBox()
        parts.setAccessibleName(txt('Parts'))
        parts.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        parts.setIconSize(QSize(28,28))
        for i, part in enumerate(T.part_list):
            parts.addItem(QIcon(self.thumbnail(part,i)), n[part.id], part.id)
            if part.id == self.sel[0]:
                parts.setCurrentIndex(i)
        parts.activated.connect(lambda i: self.choose_part(parts.itemData(i)))
        self.head.addLayout(row(parts, make_button('Parts', self.list_parts)))
        self.head.addLayout(row(make_button('Isolate part', self.isolate),
                                make_button('Show all', self.show_all),
                                make_button('Rename', lambda: self.relabel(self.sel[0]))))
        if self.tool:
            self.head.addWidget(make_button('‹ All tools', lambda: self.pick_tool(None), help_text='Discard preview'))
            self._settings()
            return

        self.search.show()
        for group, keys in tools.GROUPS.items():
            title = label(group, 'eyebrow')
            title.setContentsMargins(2, 6, 0, 0)
            grid = QGridLayout()
            grid.setSpacing(5)
            grid.setColumnStretch(0,1)
            grid.setColumnStretch(1,1)
            self.pan.addWidget(title)
            self.pan.addLayout(grid)
            buttons = []
            for key in keys:
                name, hint = tools.TOOLS[key]
                button = make_button(name, lambda key=key: self.pick_tool(key), help_text=hint)
                button.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
                button.setObjectName('catalogTool')
                buttons.append(button)
            self.catalog.append((title,grid,buttons))
        self.no_tools = label('No matching tools.', 's')
        self.pan.addWidget(self.no_tools)
        self.filter_tools(self.search.text())
        self.tool_actions.addWidget(self.history_button())

    def filter_tools(self, query):
        if not getattr(self, 'catalog', None): return
        import unicodedata
        def normalized(text):
            return unicodedata.normalize('NFKD', text.casefold()).encode('ascii','ignore')
        term = normalized(query.strip())
        total = 0
        for title, grid, buttons in self.catalog:
            count = 0
            for button in buttons:
                grid.removeWidget(button)
                match = term in normalized(title.text() + ' ' + button.text())
                if match:
                    grid.addWidget(button, count//2, count%2)
                    count += 1
                button.setVisible(match)
            title.setVisible(bool(count))
            total += count
        self.no_tools.setVisible(not total)
        self.panel.verticalScrollBar().setValue(0)

    def list_parts(self):
        self.sel = self.tmp = self.v2.point = None
        self.search.clear()
        self.draw()
        self.mode()

    def history_button(self):
        button = make_button(txt('Corrections made') + f' ({self.p.pos})', self.history)
        button.setEnabled(bool(self.p.pos))
        return button

    def limited(self, op):
        """BySize restricts a correction to the current size when requested."""
        return op

    def change_title(self, op):
        return tools.describe(op, self.p.part_names)

    def update_history(self):
        p = self.p
        self.timeline.setEnabled(not self.busy)
        state = id(p), p.pos, len(p.edits), id(p.edits), tuple(p.part_names.items())
        if getattr(self, 'displayed_steps', None) == state:
            return
        self.displayed_steps = state
        self.timeline.clear()
        self.timeline.addItem(txt('Initial outfit'))
        for index, op in enumerate(p.edits, 1):
            title = self.change_title(op)
            if op.get('auto'):
                title += txt(' (automatic)')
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
        if self.busy or not 0 <= target <= len(self.p.edits) or target == self.p.pos:
            self.timeline.setCurrentRow(self.p.pos)
            return
        step = self.p.undo if target < self.p.pos else self.p.redo
        if hasattr(self, 'timer'):
            self.timer.stop()
        while self.p.pos != target and step():
            pass
        self.tmp = None
        self.show_history_state()

    def show_history_state(self):
        self.refresh()

    def history(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(txt('Corrections made'))
        items = QListWidget()
        for i, op in enumerate(self.p.edits[:self.p.pos], 1):
            suffix = txt(' (automatic)') if op.get('auto') else ''
            items.addItem(f'{i}. {tools.describe(op, self.p.part_names)}{suffix}')
        dialog.setLayout(column(items,make_button('Close',dialog.accept),margin=12))
        dialog.resize(480,380)
        dialog.exec()

    def isolate(self):
        self.tmp = None
        self.hidden_items = {p.id for p in self.p.T.part_list if p.id != self.sel[0]}
        self.draw()
        self.mode(keep=True)

    def show_all(self):
        self.tmp = None
        self.hidden_items.clear()
        self.draw()
        self.mode(keep=True)

    def thumbnail(self, p, i):
        k = (self.p, p.id); self._thumb_cache = getattr(self, '_thumb_cache', {}); self._thumb_cache = {a: b for a, b in self._thumb_cache.items() if a[0] is self.p}
        if k not in self._thumb_cache: c = (p.Y.min(0) + p.Y.max(0)) / 2; h = max(np.ptp(p.Y[:, 1]), np.ptp(p.Y[:, 0])) * 1.1; self._thumb_cache[k] = QPixmap.fromImage(renderer.Studio.shared().image([renderer.RenderItem(p.Y, p.T, p.N, COLOURS[i % len(COLOURS)], double=p.double)], renderer.Camera(c, h, 25), 76, 76, (1, 1, 1)))
        return self._thumb_cache[k]
    def choose_part(self, id): self.hidden_items.discard(id); X = self.X[id]; self.sel = (id, int(np.linalg.norm(X - np.median(X, 0) - [0, 0, .1], axis=1).argmin())); self.v2.point = None; self.tmp = None; self.draw(); self.mode(keep=True)
    def relabel(self, id):
        t, ok = QInputDialog.getText(self, txt('Rename'), txt('Name of the part:'), text=self.p.part_names[id])
        if ok and t.strip(): self.p.part_names[id] = t.strip()[:40]; self.save_project(); self.mode(keep=True)
    def pick_tool(self, o): self.tool = None if self.tool == o else o; self.tmp = None; self.draw(); self.mode(keep=True)
    def _settings(self):
        o = self.tool; t, a = tools.TOOLS[o]; c = QFrame(); c.setObjectName('c'); l = column(label(t, 'q'), label(a, 's'), margin=12); c.setLayout(l); self.pan.addWidget(c); self.card = c; im = QLabel(); im.setPixmap(self._drawing(o)); im.setAlignment(Qt.AlignCenter); l.addWidget(im); self.inputs = {}; id = self.sel[0]
        def slider(title, key, smallest, largest, val, unit_label, step=1.):
            # Count increments from the minimum, including steps larger than one.
            q = QSlider(Qt.Horizontal)
            q.setRange(0, round((largest - smallest) / step))
            q.setAccessibleName(txt(title))
            b = QDoubleSpinBox()
            b.setDecimals(0 if step >= 1 else 1)
            b.setRange(smallest, largest)
            b.setSingleStep(step)
            b.setSuffix(' ' + unit_label)
            b.setValue(val)
            q.setValue(round((val - smallest) / step))

            def sync(value):
                previous = q.blockSignals(True)
                q.setValue(round((value - smallest) / step))
                q.blockSignals(previous)
                self.timer.start(350)

            q.valueChanged.connect(lambda index: b.setValue(smallest + index * step))
            b.valueChanged.connect(sync)
            self.inputs[key] = b
            l.addWidget(label(title))
            l.addLayout(row(q, b))
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.timeout.connect(self.preview); local_weight = False
        if (o in tools.POINT_TOOLS or o == 'lay') and self.v2.point is None:
            l.addWidget(label('Click the fabric in the 3D view to set the centre.', 's'))
            return
        if o == 'layer_move' and not self.piece_card(l): return
        if o == 'lay' and trims.nearest(self.p.T, self.X, *self.sel) is None:
            l.addWidget(label('I cannot find a belt or a braid here. Click closer to it.', 's'))
            return
        if o in own.TOOLS: self.own_settings(o, l); return
        if o in tools.SCULPT:
            slider('Strength', 'v', *tools.SCULPT[o])
            local_weight = True
        elif o == 'axis_scale':
            for axis, title in enumerate(('Width', 'Height', 'Depth')):
                slider(title, axis, -50, 60, 0, '%')
            local_weight = True
        elif o in ('move_part', 'layer_move'): most = 60 if o == 'move_part' else 30; [slider(n, k, -most, most, 0, 'mm', .5) for n, k in (('Left or right', 0), ('Down or up', 1), ('Back or front', 2))]; local_weight = o == 'move_part'
        elif o == 'turn': [slider(n, k, -45, 45, 0, '°') for n, k in (('Tilt forward or back', 0), ('Turn around itself', 1), ('Tilt sideways', 2))]
        elif o == 'resize_part': slider('Size', 'v', -40, 40, 0, '%')
        elif o == 'widen': z = QComboBox(); z.addItem(txt('Whole part'), None); [z.addItem(txt(n), i) for i, (n, _) in enumerate(tools.AREAS)]; z.currentIndexChanged.connect(lambda *_: self.timer.start(100)); self.inputs['region'] = z; l.addLayout(row(label('Area', folded=False), z)); slider('Width', 'v', -30, 30, 0, '%'); local_weight = True
        elif o == 'lengthen': slider('Length', 'v', -40, 40, 0, '%')
        elif o == 'push_off': slider('Distance from the skin', 'v', .5, 8, 1.5, 'mm', .1); local_weight = True
        elif o == 'smooth_out': slider('Strength', 'v', 5, 200, 40, ''); local_weight = True
        elif o == 'lay': slider('Extra gap', 'v', 0, 5, 0, 'mm', .1)
        elif o == 'hang': slider('Strength', 'v', 10, 100, 70, '%', 5)
        elif o == 'softness': slider('Softness (low: follows the body, high: hangs straight)', 'v', .2, 4, 1.6, '', .1)
        elif o == 'original_shape': slider('Size', 'v', 50, 160, 100, '%'); slider('Only treat items smaller than', 'dimension', 2, 60, 20, 'cm')
        elif o == 'on_top':
            z = QComboBox(); x = np.median(self.X[id], 0); [z.addItem(self.p.part_names[p.id], p.id) for p in sorted(self.p.T.part_list, key=lambda p: np.linalg.norm(self.X[p.id][::9] - self.X[id][self.sel[1]], axis=1).min()) if p.id != id]
            if not z.count(): l.addWidget(label('This outfit has only one part.')); return
            self.inputs['other'] = z; z.currentIndexChanged.connect(lambda *_: self.timer.start(100)); l.addWidget(label(txt('“{component}” goes in front of:', component=self.p.part_names[id]))); l.addWidget(z); slider('Gap between the two', 'v', .3, 8, 1, 'mm', .1); local_weight = True
        elif o == 'brush':
            q = QDoubleSpinBox(); q.setRange(.5, 15); q.setValue(4); q.setSuffix(' cm'); self.inputs['r'] = q; m = QCheckBox(txt('Do the same on the other side')); self.inputs['mirror'] = m; l.addLayout(row(label('Brush size', folded=False), q)); l.addWidget(m); l.addWidget(label('Press on the fabric in “Your outfit” and drag. Turn to the side view to pull forward or back.', 's')); return
        elif o in ('smooth_brush', 'restore_brush'):
            q = QDoubleSpinBox(); q.setRange(.5, 15); q.setValue(self.brush_size); q.setSuffix(' cm'); q.valueChanged.connect(lambda v: setattr(self, 'brush_size', v)); self.inputs['r'] = q; l.addLayout(row(label('Brush size', folded=False), q)); slider('Strength', 'v', 10, 100, self.brush_strength, '%', 5); self.timer.timeout.disconnect(); self.inputs['v'].valueChanged.connect(lambda v: setattr(self, 'brush_strength', v))
            m = QCheckBox(txt('Do the same on the other side')); m.setChecked(self.brush_mirror); m.toggled.connect(lambda v: setattr(self, 'brush_mirror', v)); self.inputs['mirror'] = m; l.addWidget(m); l.addWidget(label('Rub the fabric in “Your outfit” with the left button held down. Rub again to smooth more. To turn the view, start next to the outfit.' if o == 'smooth_brush' else 'Rub the fabric in “Your outfit” with the left button held down. Only the rubbed spot goes back, the other corrections stay. To turn the view, start next to the outfit.', 's')); return
        elif o == 'hide_skin': l.addWidget(label('Skin closely covered by this part is removed from the pack. If the fabric is see-through, you would see a hole.')); self.tool_actions.addWidget(make_button('Apply', lambda: self.do_edit(dict(tool='hide_skin', ids=[id])), True)); return
        if local_weight: k = QCheckBox(txt('Only around the clicked point')); k.setChecked(o in tools.POINT_TOOLS); k.setEnabled(self.v2.point is not None and o not in tools.POINT_TOOLS); k.toggled.connect(lambda *_: self.timer.start(100)); self.inputs['local_weight'] = k; r = QDoubleSpinBox(); r.setRange(2, 40); r.setValue(9); r.setSuffix(' cm'); r.valueChanged.connect(lambda *_: self.timer.start(350)); self.inputs['reach'] = r; l.addWidget(k); l.addLayout(row(label('Radius', folded=False), r))
        self.recall_settings(l, o, id)
        self.tool_actions.addLayout(row(make_button('Preview', self.preview), make_button('Apply', lambda: self.do_edit(self.edit()), True)))

    def recall_settings(self, l, o, id):
        if self.p is None: return
        scope = self.limited(dict(tool=o, ids=[id])).get('only')
        for index in range(self.p.pos - 1, -1, -1):
            previous = self.p.edits[index]
            if previous.get('only') != scope:
                continue
            if previous.get('tool') != o or previous.get('ids') != [id] or 'amount' not in previous:
                continue
            amount = previous['amount']
            if o == 'original_shape':
                amount = amount * 100
            values = amount if isinstance(amount, list) else [amount]
            keys = range(3) if len(values) == 3 else ['v']
            if len(values) == len(keys) and all(key in self.inputs for key in keys):
                last_size = previous.get('dimension')
                last_radius = previous.get('reach')
                def recall():
                    for key, value in zip(keys, values):
                        self.inputs[key].setValue(value)
                    if last_size is not None and 'dimension' in self.inputs:
                        self.inputs['dimension'].setValue(last_size * 100)
                    if last_radius is not None and 'reach' in self.inputs:
                        self.inputs['reach'].setValue(last_radius * 100)
                        self.inputs['local_weight'].setChecked(self.v2.point is not None)
                l.addWidget(label(tools.describe(previous, self.p.part_names), 's'))
                l.addWidget(make_button('Reuse values', recall))
                l.addWidget(label('Apply adds a new correction.', 's'))
            break

    def piece_card(self, l): return True       # filled by by_size.py
    def _drawing(self, o):
        self._drawing_cache = getattr(self, '_drawing_cache', {})
        if o not in self._drawing_cache: self._drawing_cache[o] = illustrations.drawing(o)
        return self._drawing_cache[o]
    def edit(self):
        o = self.tool; c = self.inputs; g = dict(tool=o, ids=[self.sel[0]]); g['amount'] = [c[k].value() for k in range(3)] if o in ('move_part', 'layer_move', 'turn', 'axis_scale') else c['v'].value()
        if o == 'original_shape': g['amount'] /= 100; g['dimension'] = c['dimension'].value() / 100
        if 'region' in c and c['region'].currentData() is not None: g['region'] = c['region'].currentData()
        if 'other' in c: g['other'] = c['other'].currentData()
        if 'local_weight' in c and c['local_weight'].isChecked(): g['centre'] = list(self.sel); g['reach'] = c['reach'].value() / 100
        if o == 'lay': g['centre'] = list(self.sel)
        if o == 'layer_move': g['vertex'] = int(self.sel[1])
        return g
    def preview(self):
        if self.pages.currentWidget() is not self.p_outfit: return
        if self.busy: self.timer.start(300); return
        if not self.tool or not self.sel: return
        g = self.edit(); p, f, X = self.p, self.shape_name(), self.X; o = self.tool
        card = self.card
        def completed(Y):
            if self.card is card and self.tool == o: self.tmp = Y; self.draw(); self.l_info.setText(txt('Preview. Click Apply to keep this change.'))
        self.set_busy(True)
        t = Job(self.after_skin(lambda d: p.replay(f, X, g)))
        self.jobs.append(t)
        t.completed.connect(lambda r: self._finished(t) or completed(r)); t.failed.connect(lambda m, d: self._finished(t) or self.show_error(m, d)); self._guard = getattr(self, '_guard', [])[-6:] + [t]; t.start()
    brush_size, brush_strength, brush_mirror = own.BRUSH, 50., False       # kept from one stroke to the next       # kept from one stroke to the next
    def rub_fabric(self, spot, is_last):
        """Smooth Brush and Restore Brush: the fabric follows the mouse at once; the skin and the belts are checked when the button is released."""
        back = self.tool == 'restore_brush'
        if self.busy or self.tool not in ('smooth_brush', 'restore_brush') or 'r' not in self.inputs: self.stroke = None; return
        if not is_last:
            id, v, P = spot; P = self.at_rest(id, v, P); p = self.p.T.component(id); X = self.X[id]; r = self.inputs['r'].value() / 100
            if self.stroke is None: self.stop_skin(); self.stroke = dict(id=id, vertex=v, last=P, left=np.ones(len(X)), rounds=tools.rub_rounds(p, X, r), seams=tools.seam_points(self.p.T, id), limit=round(.15 * r, 5), home=self.p.state(self.shape_name(), 0)[id] if back else None); amount = 1.
            else: amount = float(np.linalg.norm(P - self.stroke['last'])) / (.5 * r)
            s = self.stroke
            if amount < .1: return
            for m in ([1, -1] if self.inputs['mirror'].isChecked() else [1]):
                a, b = s['last'] * [m, 1, 1], P * [m, 1, 1]; near = v if m == 1 else int(np.linalg.norm(X - b, axis=1).argmin())
                if m == 1 or np.linalg.norm(X[near] - b) < r: s['left'] *= (1 - tools.rub_weight(p, X, a, b, r, .01 * self.inputs['v'].value(), near, back)) ** min(amount, 4.)
            s['last'] = P; seen = np.zeros(len(X), bool); seen[self.seen_faces(p)] = True; s['weight'] = np.where(seen, 1 - s['left'], 0)       # not the pieces that are switched off
            self.tmp = dict(self.X); self.tmp[id] = tools.restore(X, s['home'], self.back_home(s)) if back else tools.rub(p, X, s['weight'], s['rounds'], s['seams'], s['limit']); self.draw(); return
        s, self.stroke = self.stroke, None
        if s is None: return
        if back:
            self.sel = (s['id'], s['vertex']); op = self.back_home(s)
            if np.abs(self.X[s['id']] - s['home'])[op['where_at']].max(initial=0) > 1e-6: self.do_edit(op)
            else: self.tmp = None; self.draw(); self.l_info.setText(txt('This spot already has the converted shape.'))
            return
        k = np.flatnonzero(s['weight'] > .005)
        if len(k): self.sel = (s['id'], s['vertex']); self.do_edit(dict(tool='smooth_brush', ids=[s['id']], where_at=k.tolist(), weight=np.round(s['weight'][k], 3).tolist(), rounds=s['rounds'], limit=s['limit']))
    def back_home(self, s):
        """Edit of the Restore Brush for this stroke. Rubbed enough, a point goes back completely."""
        w = np.where(s['weight'] > .97, 1., np.round(s['weight'], 3)); k = np.flatnonzero(w > .005); return dict(tool='restore_brush', ids=[s['id']], where_at=k.tolist(), weight=w[k].tolist())
    def drag_fabric(self, grabbing, dep, is_last):
        if self.busy or 'r' not in self.inputs: return
        if self.moving is not None and self.seen_at is not None: self.play_or_pause()       # the pose waits for the mouse
        self.stop_skin(); id, v, P = grabbing; P = self.at_rest(id, v, P); r = self.inputs['r'].value() / 100; X = self.X[id]; dep = self.drag_at_rest(id, v, np.asarray(dep)); ds = np.zeros_like(X)
        for m in ([1, -1] if self.inputs['mirror'].isChecked() else [1]): u = np.clip(np.linalg.norm(X - P * [m, 1, 1], axis=1) / r, 0, 1); ds += ((1 - u * u) ** 2)[:, None] * dep * [m, 1, 1]
        if not is_last: self.tmp = dict(self.X); self.tmp[id] = X + ds; self.draw(); return
        k = np.flatnonzero(np.abs(ds).max(1) > 1e-5)
        if len(k): self.sel = (id, v); self.do_edit(dict(tool='brush', ids=[id], where_at=k.tolist(), vec=np.round(ds[k], 5).ravel().tolist()))

    # ----- end
    def unused_name(self):
        b = re.sub(r'[\\/:*?"<>|]+', ' ', self.p.pack.title).strip(); d = Path(config.read_data().get('outputs') or self.usual_folder()); i = 1
        n = re.sub(r'[\\/:*?"<>|]+', ' ', self.body_name())
        while (d / f'{b} {n} v{i}.pmp').exists(): i += 1
        return d / f'{b} {n} v{i}.pmp'
    def export_pack(self):
        f, _ = QFileDialog.getSaveFileName(self, txt('Create the pack'), str(self.unused_name()), txt('Penumbra pack (*.pmp)'), options=QFileDialog.DontConfirmOverwrite)
        if f: self.write_data(f if f.lower().endswith('.pmp') else f + '.pmp')
    def write_data(self, f):
        config.remember(outputs=str(Path(f).parent)); p = self.p
        def completed(r): saved = self.save_project(quiet=True); self.go_to(self.p_outfit); b = QMessageBox(QMessageBox.Information, txt('Pack created'), txt(own.SAY['created'], pack=Path(r).name), parent=self); saved or b.setInformativeText(txt('The pack is complete, but your project could not be saved.') + '\n\n' + self.unsaved); d = b.addButton(txt('Open the folder'), QMessageBox.ActionRole); b.addButton(txt('Close'), QMessageBox.AcceptRole); self.dialog = b; b.exec(); b.clickedButton() is d and QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(r).parent)))
        self.run_job(lambda d: p.export_pack(f), completed, 'Creating the pack')
    def about(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(txt('About') + ' · ' + NAME)
        dialog.setMinimumWidth(440)
        icon = QLabel()
        icon.setAlignment(Qt.AlignCenter)
        icon.setPixmap(self.windowIcon().pixmap(88, 88))
        name = label(NAME, 't')
        version = label(version_text(), 'eyebrow')
        description = label(help_text.about())
        description.setMaximumWidth(430)
        for item in (name,version,description):
            item.setAlignment(Qt.AlignCenter)
        dialog.setLayout(column(icon,name,version,description,
            make_button('Close',dialog.accept,True),margin=32,gap=15))
        self.dialog = dialog
        dialog.exec()

    def help_text(self):
        D = QDialog(self); D.setWindowTitle(txt('Help')); D.resize(820, 720); t = QTextBrowser(); t.setOpenLinks(False); t.setHtml(help_text.guide())
        def url(u):
            k, v = u.toString().split(':', 1); D.accept()
            if self.pages.currentWidget() is not self.p_outfit: return self.show_error(txt('Open an outfit first to use this tool.'))
            if k != 'tool' or v not in tools.TOOLS: return
            self.tmp = None
            self.tool = v
            self.draw()
            self.mode(keep=True)
        t.anchorClicked.connect(url); D.setLayout(column(t, row(None, make_button('Close', D.accept, True)), margin=14)); self.dialog = D; D.exec()

    # ----- new versions
    def _build_updates(self):
        """Settings: look for a new version now, or once a day when the program opens."""
        self.b_update = make_button('Look for an update', self.look_for_update)
        if updates.in_flatpak(): self.b_update.setText(txt('Open the download page')); return row(self.b_update, None)
        c = QCheckBox(txt('Look for a new version once a day, when the program opens')); c.setToolTip(txt('Only the list of versions on GitHub is read.')); c.setChecked(config.read_data().get('updates', True) is not False); c.toggled.connect(lambda v: self.keep_settings(updates=v)); return row(c, None, self.b_update)
    def look_for_update(self, manual=True):
        if manual and updates.in_flatpak(): QDesktopServices.openUrl(QUrl(updates.PAGE)); return
        if manual: self.b_update.setEnabled(False); self.b_update.setText(txt('Looking…'))
        def work():
            try: r = updates.look()
            except Exception as e: r = e
            try: self.update_read.emit(r, manual)
            except RuntimeError: pass       # window closed in the meantime
        threading.Thread(target=work, daemon=True).start()       # never holds back the window, even without internet
    def _update_read(self, r, manual):
        if manual: self.b_update.setEnabled(True); self.b_update.setText(txt('Look for an update'))
        if isinstance(r, Exception):
            if manual: self.show_error(str(r))
            return
        try: d = config.write_data(update_check=time.time())
        except OSError: d = config.read_data()
        if manual and not r: b = QMessageBox(QMessageBox.Information, self.windowTitle(), txt('You already have the latest version: {version}.', version=config.VERSION), parent=self); self.dialog = b; b.exec()
        elif r and (manual or r['version'] != d.get('skipped_version')): self.new_version = r; self.offer_update(manual)
    def offer_update(self, manual=False):
        """Show the new version, once. By itself, only on the home page: never over a conversion or an outfit."""
        d = self.new_version
        if not d or self.busy or self.closing or not (manual or self.pages.currentWidget() is self.p_home): return
        if QApplication.activeModalWidget() or QApplication.activePopupWidget(): QTimer.singleShot(1000, lambda: self.offer_update(manual)); return
        self.new_version = None; D = QDialog(self); D.setWindowTitle(txt('New version')); D.resize(620, 520); t = QTextBrowser(); t.setOpenExternalLinks(True); t.setMarkdown(d['notes']); size = d['file'] and round(d['file']['size'] / 1000000)
        def skip(): config.remember(skipped_version=d['version']); D.reject()
        D.setLayout(column(label(txt('{name} {version} is available', name=updates.NAME, version=d['version']), 't'), label(txt('You have version {version}.', version=config.VERSION), 's'), t, label(txt('The file ({size} MB) goes to your downloads folder. The version you are using stays where it is.', size=size) if size else txt('The download page opens in your browser.'), 's'), row(make_button('Skip this version', skip), None, make_button('Later', D.reject), make_button('Download', D.accept, True)), margin=20, gap=12)); self.dialog = D
        if D.exec() != QDialog.Accepted: return
        if not d['file']: QDesktopServices.openUrl(QUrl(d['page'])); return
        folder = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or str(Path.home()); self.run_job(lambda j: updates.download(d, folder, j), self._update_ready, 'Downloading the new version', can_cancel=True)
    def _update_ready(self, f):
        self.go_to(self.before); b = QMessageBox(QMessageBox.Information, txt('New version'), txt('<b>{file}</b> is in your downloads folder.', file=escape(f.name)), parent=self); b.setInformativeText(txt('Close this window, then open the new file. Your projects, your bodies and your settings are kept.')); o = b.addButton(txt('Open the folder'), QMessageBox.AcceptRole); b.addButton(txt('Close'), QMessageBox.RejectRole); self.dialog = b; b.exec()
        if b.clickedButton() is o: QDesktopServices.openUrl(QUrl.fromLocalFile(str(f.parent)))


def run(kind, file_path=None, lang=None):
    """Start the program. kind: its window."""
    a = application(lang); a.main_window = f = kind(); f.show()
    if bodies.ready() and updates.is_due(): f.look_for_update(manual=False)
    if file_path and Path(file_path).is_file() and bodies.ready(): f.open_file(Path(file_path).resolve())
    return a.exec()
