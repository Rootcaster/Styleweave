"""Pages of the programs that start from a mod: library, variants to convert, options of the mod. Used together with window.py."""
from functools import lru_cache
from .widgets import *
from . import pack as packs, toggles
from .bodies import JEWELS, PLACES
from .pack import NAMES, Pack
ARCHIVES = '.pmp', '.zip', '.ttmp2', '.ttmp'


@lru_cache(maxsize=256)
def listed_packs(f, modified, size):
    """Packs of an archive, read again only if the file changed."""
    return packs.packs_inside(f)
def read_pack(f, member=None):
    p = Pack(f, member); [p.garments(k) for k in p.options]; return p       # compared here, in the background


class FromMod:
    # ----- filled by each program
    def _home_buttons(self): return [make_button('Mods installed in Penumbra', self.show_installed), make_button('Open a mod folder…', self.choose_mod_folder)]
    def _build_goal(self): raise NotImplementedError       # card of the new bodies, on the right of the variants
    def fill_goal(self): pass       # for the mod that has just been read
    def show_bases(self): pass       # below the variants
    def goal(self): raise NotImplementedError       # what to convert to
    def open_file(self, f): self.load_mod(str(f)) if f.is_dir() or f.suffix != '.json' or f.parent != config.PROJECTS.resolve() else super().open_file(f)

    # ----- library
    def start(self): super().start(); self.setAcceptDrops(True)
    def _build_home(self, w):
        self.library = QStackedWidget()
        self.files = QListWidget()
        self.order = QComboBox()
        self.order.addItems([txt('Newest first'),txt('Mod name'),txt('File size')])
        self.order.activated.connect(lambda _: self.list_files())
        self.files.itemActivated.connect(lambda _: self.open_selected())
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(txt('Search mods…'))
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self.filter_files)
        self.filter.returnPressed.connect(self.open_selected)
        self.folder = label('', 's')
        self.counter = label('', 's', False)
        self.open_item = make_button(txt('Set up conversion  →'), self.open_selected, True)
        self.files.currentRowChanged.connect(lambda i: self.open_item.setEnabled(i >= 0))
        body = page(column(label(txt('Library'), 't'), self.folder,
            row(self.filter,self.order, make_button(txt('Change folder'), self.choose_folder)),
            self.files, row(self.counter, None, self.open_item), margin=24, gap=15))
        body.setObjectName('card')
        self.library.addWidget(body)
        self.recent = QVBoxLayout()
        self.t_rec = label('Your outfits', 'q')
        g = QScrollArea()
        g.setWidgetResizable(True)
        g.setWidget(page(self.recent))
        self.library.addWidget(page(column(label(txt('Saved projects'), 't'), self.t_rec, g, margin=20)))
        icon = QLabel()
        icon.setPixmap(QIcon(str(Path(__file__).with_name(f'{NAME.lower()}.svg'))).pixmap(46,46))
        self.sections = QButtonGroup(self)
        nav = []
        for i, name in enumerate((txt('Library'), txt('My projects'))):
            b = make_button(name, lambda i=i: self.library.setCurrentIndex(i))
            b.setObjectName('nav')
            self.sections.addButton(b, i)
            b.setCheckable(True)
            nav.append(b)
        nav[0].setChecked(True)
        launch = make_button(txt('＋  Open a mod'), self.choose_mod, True)
        launch.setMinimumHeight(44)
        motto = label(txt(phrase()), 'phrase')
        motto.setMinimumHeight(2 * motto.fontMetrics().lineSpacing())       # one or two lines: the buttons below stay in place
        motto.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        rail = page(column(row(icon,label(NAME,'brand',False),None), motto,
            launch, label(txt('Or drop a PMP, TTMP2, ZIP or mod folder into this window.'), 's'),
            *nav, *self._home_buttons(), None, make_button('Settings',lambda: self.go_to(self.p_setup)),
            row(make_button('Help',self.help_text),make_button('About',self.about)),
            self.language_menu(), label(version_text(), 's', False), margin=20,gap=14))
        rail.setObjectName('rail')
        rail.setFixedWidth(266)
        layout = QHBoxLayout(w)
        layout.setContentsMargins(18,18,18,18)
        layout.setSpacing(16)
        layout.addWidget(rail)
        layout.addWidget(self.library,1)
        QShortcut(QKeySequence.Open,w,self.choose_mod).setContext(Qt.WidgetWithChildrenShortcut)

    def fill_home(self): self.list_files()
    def show_installed(self):
        m = config.read_data().get('mods') or config.guess_folders()[0]
        if not m or not Path(m).is_dir(): return self.show_error(txt('Your Penumbra mod folder was not found. Choose it in the settings.'))
        self.library.setCurrentIndex(0); self.sections.button(0).setChecked(True)
        if self.keep_settings(last_folder=m): self.list_files()
    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self,txt('Mods folder'),self.folder.text())
        if folder:
            if self.keep_settings(last_folder=folder): self.list_files()
    def choose_mod_folder(self):
        start = config.read_data().get('mods') or config.read_data().get('last_folder') or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, txt('Choose a Penumbra mod folder'), start)
        if not folder: return
        if not (Path(folder) / 'meta.json').is_file(): return self.show_error(txt('This folder is not a Penumbra mod (meta.json is missing).'))
        self.load_mod(folder)

    def list_files(self):
        root = Path(config.read_data().get('last_folder') or Path.home())
        self.folder.setText(str(root))
        self.files.clear()
        try:
            all_items = list(root.iterdir())
        except OSError:
            all_items = []
        entries = []
        for f in all_items:
            try:
                if f.is_dir():
                    if (f / 'meta.json').is_file(): entries.append(((f / 'meta.json').stat(), f, None, f.name, True))
                    continue
                if f.suffix.lower() not in ARCHIVES or not f.is_file(): continue
                stat = f.stat()
                members = [None] if f.suffix.lower() != '.zip' else listed_packs(f, stat.st_mtime_ns, stat.st_size)
            except (OSError, ValueError, *DAMAGED): continue       # not an archive that can be opened
            entries += [(stat, f, m, f'{m}   ·   {f.name}' if m else f.name if f.suffix.lower() == '.zip' else f.stem, False) for m in members]
        key = (lambda e: -e[0].st_mtime,lambda e: e[3].casefold(),lambda e: (0 if e[4] else -e[0].st_size, e[3].casefold()))[self.order.currentIndex()]
        for stat,f,member,title,installed in sorted(entries,key=key):
            item = QListWidgetItem(title)
            item.setData(Qt.UserRole,str(f))
            item.setData(Qt.UserRole + 1,member)
            item.setToolTip(txt('Installed in Penumbra') if installed else f"{title if member else f.name}   ·   {stat.st_size / 1048576:.1f} {txt('MB')}   ·   {time.strftime('%d/%m/%Y',time.localtime(stat.st_mtime))}")
            self.files.addItem(item)
        self.filter_files(self.filter.text())

    def filter_files(self,text):
        found = []
        for i in range(self.files.count()):
            item = self.files.item(i)
            item.setHidden(text.casefold() not in item.text().casefold())
            if not item.isHidden(): found.append(i)
        self.files.setCurrentRow(found[0] if found else -1)
        self.open_item.setEnabled(bool(found))
        self.counter.setText(txt('Mods found: {n}', n=len(found)) if found else txt('No mods found in this folder.'))

    def open_selected(self):
        item = self.files.currentItem()
        if item and not item.isHidden() and not self.busy:
            self.load_mod(item.data(Qt.UserRole), item.data(Qt.UserRole + 1))

    def choose_mod(self):
        f, _ = QFileDialog.getOpenFileName(self, txt('Choose a mod'), config.read_data().get('last_folder', str(Path.home())), txt('Penumbra or TexTools mods (*.pmp *.zip *.ttmp2 *.ttmp *.PMP *.ZIP *.TTMP2 *.TTMP)'))
        if f: self.load_mod(f)
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and self.pages.currentWidget() in (self.p_home, self.p_choices): e.acceptProposedAction()
    def dropEvent(self, e):
        f = next((p for u in e.mimeData().urls() if (p := u.toLocalFile()) and (p.lower().endswith(ARCHIVES) or (Path(p).is_dir() and (Path(p) / 'meta.json').is_file()))), None)
        QTimer.singleShot(0, lambda f=f: self.load_mod(f) if f else self.show_error(txt('Drop a .pmp, .ttmp2, .zip file or a Penumbra mod folder saved on your computer.')))       # after the drop: the other program is waiting
    def load_mod(self, f, member=None):
        if self.busy: return
        config.remember(last_folder=str(Path(f).parent)); self.run_job(lambda d: read_pack(f, member), self.show_choices, 'Reading the mod')

    # ----- choosing the variants
    def _build_choices(self, w):
        self.t_choices = label('', 't'); self.g_choices = QVBoxLayout(); self.l_notice = label('', 's'); g = QScrollArea(); g.setWidgetResizable(True); g.setWidget(page(self.g_choices))
        options = page(column(label(txt('01    /    MOD PARTS'),'eyebrow'),
            label('The recommended choices are already made. You can simply click Convert.', 's'),g,
            margin=22,gap=14))
        options.setObjectName('card')
        self.g_choices.setSpacing(14)
        w.setLayout(column(row(make_button(own.SAY['home'], self.show_home),None,label(txt('{name}    /    SETUP', name=NAME.upper()),'eyebrow',False)),
            self.t_choices,row(options,self._build_goal()),self.l_notice,margin=26,gap=18))
        w.layout().setStretch(2,1)
    def show_choices(self, p):
        self.pack = p; self.t_choices.setText(p.title); self.fill_goal(); empty(self.g_choices); self.combos = {}; self.l_notice.setText('\n'.join(p.notice))
        if len(p.inside) > 1:       # a .zip with one pack per body
            z = QComboBox(); short = [Path(n).stem for n in p.inside]; [z.addItem(s if short.count(s) == 1 else n, n) for s, n in zip(short, p.inside)]; z.setCurrentIndex(p.inside.index(p.internal)); z.setMinimumWidth(360); l = label('Version of the mod', folded=False); l.setMinimumWidth(130); self.g_choices.addLayout(row(l, z, None)); self.c_inside = z
            z.activated.connect(lambda i: p.inside[i] != self.pack.internal and self.run_job(lambda d: read_pack(p.pack_path, p.inside[i]), self.show_choices, 'Reading the mod', lambda m, d: (z.setCurrentIndex(p.inside.index(p.internal)), self.show_error(m, d))))
        for pl in PLACES + JEWELS:
            if pl not in p.options: continue
            c = QComboBox(); r = p.suggest(pl); all_titles = [o['title'] for o in p.options[pl]]
            for i, o in enumerate(p.options[pl]): c.addItem(o['title'] + (f' ({o['group']["Name"]})' if all_titles.count(o['title']) > 1 and o['group'].get('Name') else '') + (txt(' (recommended)') if i == r else ''), i)
            c.addItem(txt('Do not convert'), -1); c.setCurrentIndex(r); c.setMinimumWidth(360); self.combos[pl] = c; l = label(f'<b>{txt(NAMES[pl])}</b>', folded=False); l.setMinimumWidth(130); self.g_choices.addLayout(row(l, c, None)); G = p.garments(pl)
            if max(G) > 0:
                mixed = len(set(G)) < len(G); h = label('These choices are different garments, some of them for several bodies. Take the garment you like, then the body.' if mixed else 'These choices are different garments, not different bodies. Take the one you like.', 's'); h.setContentsMargins(142, 0, 0, 6); self.g_choices.addWidget(h)
        self.show_bases(); self.g_choices.addStretch(1); t = self.combos.get('top'); t and t.currentIndexChanged.connect(lambda _: self._top_changed()); self.go_to(self.p_choices)
    def _top_changed(self):
        i = self.combos['top'].currentData()
        for pl in JEWELS:       # a jacket worn as a jewel goes with its top
            c = self.combos.get(pl)
            if c and i >= 0 and c.currentData() >= 0 and (j := self.pack.with_top(pl, i)) is not None: c.setCurrentIndex(c.findData(j))
    def _chosen(self): return {k: c.currentData() for k, c in self.combos.items() if c.currentData() >= 0}, self.goal()
    def convert_all(self):
        ch, fo = self._chosen()
        if not ch: return self.show_error(txt('Keep at least one part of the outfit.'))
        path, member = self.pack.pack_path, self.pack.internal
        n = sum(c.isChecked() for c in self.c_shapes.values()) or 1
        def convert(job):
            p = project.Project(path, ch, fo, job, member)
            return p.convert_all(progress=lambda fraction: setattr(job, 'fraction', fraction))
        self.run_job(convert, self.show_outfit, 'Converting',
                     can_cancel=True, estimate=(f'conversion-{n}', own.TIME[0] + own.TIME[1]*n))

    # ----- options of the mod
    def _build_side(self):
        self.side_toggle = self.mod_toggle = make_button('Mod options')
        self.mod_toggle.setCheckable(True)
        self.mod_filter = QLineEdit()
        self.mod_filter.setPlaceholderText(txt('Search options…'))
        self.mod_filter.setClearButtonEnabled(True)
        self.mod_filter.textChanged.connect(self.filter_parts)
        self.mod_list = QVBoxLayout()
        self.mod_list.setSpacing(3)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page(self.mod_list))
        self.mod_count = label('', 's')
        self.mod_reset = make_button('Reset', self.reset_parts)
        self.mod_hint = label('', 's')
        self.options = page(column(label("Mod options", "q"), self.mod_hint, self.mod_filter, row(self.mod_count,None,self.mod_reset),
            scroll,label(txt('Preview only. All options remain available in Penumbra.'), 's'),margin=12))
        self.options.setMinimumWidth(230)
        self.options.setMaximumWidth(440)
        self.mod_toggle.toggled.connect(self.options.setVisible)
    def fill_side(self): self.switches, self.start_masks = toggles.read(self.p.pack, self.p.choice); self.build_visibility()
    def seen_faces(self, p): return p.T[toggles.visible(p, self.switches, self.start_masks)] if self.switches or self.start_masks.get('attributes') else p.T
    def filter_parts(self,term):
        shown = 0
        for header, buttons in self.group_widgets:
            visible = False
            for b,t in buttons:
                match = term.casefold() in (t.group+' '+t.title).casefold()
                b.setVisible(match)
                visible |= match
                shown += int(match)
            header.setVisible(visible)
        self.mod_count.setText(txt('{n} options', n=shown))

    def reset_parts(self):
        for header,buttons in self.group_widgets:
            for b,t in buttons:
                b.blockSignals(True)
                t.on = b.property('initial')
                b.setChecked(t.on)
                b.blockSignals(False)
        self.mod_filter.clear()
        self.draw()

    def build_visibility(self):
        empty(self.mod_list)
        self.group_widgets = []
        self.mod_filter.clear()
        self.mod_toggle.setChecked(bool(self.switches) and self.width() >= 1250)
        self.mod_hint.setText(txt('Check or uncheck the options built into this outfit.') if self.switches else txt('This outfit has no built-in switches.'))
        self.mod_filter.setVisible(bool(self.switches))
        self.mod_reset.setEnabled(bool(self.switches))
        present = {(p.place,name) for p in self.p.T.part_list for mesh in p.ms
                   for _,count,names in mesh.subs if count for name in names}
        for t in self.switches:
            if not self.group_widgets or self.group_widgets[-1][0].text()!=t.group:
                header = label(t.group,'eyebrow')
                header.setContentsMargins(0,12,0,5)
                self.mod_list.addWidget(header)
                self.group_widgets.append((header,[]))
            b = QCheckBox(t.title)
            b.setProperty('initial',t.on)
            b.setChecked(t.on)
            b.toggled.connect(lambda on,t=t: (setattr(t,'on',on),self.draw()))
            if t.attributes and present.isdisjoint(t.attributes):
                b.setEnabled(False)
                b.setToolTip(txt('Absent from this model'))
            self.group_widgets[-1][1].append((b,t))
            self.mod_list.addWidget(b)
        self.mod_list.addStretch()
        self.filter_parts('')
