"""Animations in the outfit page: the outfit walks, sits or dances beside the original, to see what comes through before trying it in game.

The points, the weights and the skin are those of the pack. A click stops nothing: it selects the part under the mouse. A tool, on the other hand, works on the outfit at rest."""
import struct
from .widgets import *
from . import motion, sqpack, worn

ADVICE = own.SAY.get('advice', 'If something comes through, click on it: the part is selected. Then choose a tool.')


class Movement:
    moving = None       # what follows the bones, while an animation is shown
    ready = None       # (outfit, shape, points, what the preparation gave, edits) of the last one
    exact = False       # its skin is the one of the pack, without what nobody sees at rest
    resume = False       # play again after the current work
    said = ''       # advice of the page before the animation

    # ----- filled by each program
    def skeletons(self): return own.BONES       # races whose bones carry the original and the new outfit
    def worn(self, s, shape_name, X, quick): return worn.worn(s, shape_name, X, quick)       # with {part: (points, names of the bones, weights)}, [(points, triangles, names, weights) of the skin], is this skin the one of the pack

    def _movement_line(self):
        self.c_move = QComboBox(); self.c_move.addItem(txt('At rest'), None); [self.c_move.addItem(txt(t), (f, n)) for t, f, n in motion.MOVES]; self.c_move.setAccessibleName(txt('Animation')); self.c_move.setToolTip(txt('Animations of the game, read on your computer. The game also makes long fabric, hair and chest sway: this is not shown.')); self.c_move.setMaxVisibleItems(20)
        self.b_move = make_button('▶', self.play_or_pause); self.b_move.setObjectName('play'); self.b_move.setFixedWidth(46); self.b_move.setAccessibleName(txt('Play or pause')); self.b_move.setToolTip(txt('Play or pause'))
        self.s_move = QSlider(Qt.Horizontal); self.s_move.setRange(0, 1000); self.s_move.setAccessibleName(txt('Moment of the animation')); self.s_move.setToolTip(txt('Moment of the animation')); self.s_move.setMinimumWidth(80)
        self.clock = QTimer(self); self.clock.setSingleShot(True); self.clock.timeout.connect(self._next_picture); self.phase = 0.; self.seen_at = None
        self.c_move.activated.connect(lambda _: self.choose_move()); self.s_move.valueChanged.connect(self._to_moment); self._show_controls(); return row(label('Animation', '', False), self.c_move, self.b_move, self.s_move)
    def _show_controls(self): on = self.c_move.currentData() is not None; self.b_move.setEnabled(on); self.s_move.setEnabled(self.moving is not None); self.b_move.setText('❚❚' if self.moving and self.seen_at is not None else '▶')

    def choose_move(self):
        self.phase = 0.
        if self.c_move.currentData() is None: self.to_rest(); self.s_move.setValue(0); self.p and hasattr(self, 'X') and (self.draw(), self.mode(keep=True)); return
        self.start_moving()
    def play_or_pause(self):
        if self.moving is None: return self.start_moving()
        self.seen_at = None if self.seen_at is not None else time.monotonic(); self._show_controls(); self.seen_at is not None and self.clock.start(0)
    def to_rest(self):
        """Back to the outfit at rest, on which the tools work. The chosen animation stays in the list, ready to be played again."""
        was = self.moving is not None; self.moving = None; self.seen_at = None; self.clock.stop(); self._show_controls()
        if was and self.sel and hasattr(self, 'X') and self.v2.point is not None: self.v2.point = np.array(self.X[self.sel[0]][self.sel[1]])
        if was and self.l_info.text() == txt(ADVICE): self.l_info.setText(self.said)       # what the page said before the animation
    def forget_moves(self): self.to_rest(); self.ready = None; self.exact = False; self.c_move.setCurrentIndex(0); self.phase = 0.; self.resume = False; self._show_controls()

    def _is_ready(self): return self.ready is not None and self.ready[0] is self.p and self.ready[1] == self.shape_name() and self.ready[2] is self.X and self.ready[4] == self.p.edits[:self.p.pos]
    def start_moving(self):
        move = self.c_move.currentData()
        if move is None or not self.p or not hasattr(self, 'X') or self.busy: return self._show_controls()
        p, f, X, races, done = self.p, self.shape_name(), self.X, self.skeletons(), self.p.edits[:self.p.pos]; known = self._is_ready() and self.ready[3]
        def prepare(d):
            if not sqpack.ROOT: sqpack.ROOT = str(config.read_data().get('game_dir') or config.guess_folders()[1]).rstrip('/\\') + '/game/sqpack/ffxiv/'
            try: clips = [motion.Skeleton.of(r).play(*move) for r in races]
            except (OSError, ValueError, KeyError, IndexError, StopIteration, struct.error) as e: raise ValueError(txt('This animation could not be read. Check the game folder in the settings.')) from e
            return clips, known or self._followers(p, f, X, races, True)
        def completed(r):
            self.l_info.setText(self.said)
            if p is not self.p or X is not self.X or f != self.shape_name() or self.c_move.currentData() != move: return self._show_controls()
            if not known: self.ready = p, f, X, r[1], done; self.exact = r[1][2]
            self.tool = None; self.tmp = None; self.moving = r[0]; self.seen_at = time.monotonic(); self.draw(); self.mode(keep=True); self.l_info.setText(txt(ADVICE)); self._show_controls(); self.clock.start(0); self.follow_skin()
        def failed(m, d): self.l_info.setText(self.said); self.c_move.setCurrentIndex(0); self.to_rest(); self.show_error(m, d)
        if self.moving is None: self.said = self.l_info.text()
        self.l_info.setText(txt('Preparing the animation…')); self.run_job(prepare, completed, failed=failed)

    def _followers(self, p, f, X, races, quick):
        """(original, new outfit, True if its skin is the one of the pack): what is drawn, tied to the bones."""
        T = p.T; a, b = map(motion.Skeleton.of, races); s = T.src_view; tie = lambda P, F, names, W, bones, weld=None: motion.Moving(P, geo.normals_of(P, F, geo.weld_vertices(P) if weld is None else weld), names, W, bones)
        left = {q.id: tie(q.Y, q.T, list(q.bone_weights), np.stack(list(q.bone_weights.values()), 1), a, q.fabric.w) for q in T.part_list} | {'skin': tie(s['P'], s['T'], s['bone_names'], s['W'], a) if len(s['P']) else None}
        fabric, skin, exact = self.worn(p, f, X, quick); right = {q.id: tie(fabric[q.id][0], q.T, *fabric[q.id][1:], b, q.fabric.w) for q in T.part_list}; return left, right | self._tied_skin(skin, b), exact
    def _tied_skin(self, skin, bones):
        """All the pieces of skin as one mesh."""
        if not skin: return {'skin': None, 'faces': np.zeros((0, 3), int)}
        names = sorted({n for _, _, l, _ in skin for n in l}); P = np.concatenate([k[0] for k in skin]); n = np.cumsum([0] + [len(k[0]) for k in skin]); F = np.concatenate([k[1] + i for k, i in zip(skin, n)]); W = np.zeros((len(P), len(names)), 'f4')
        for (Q, _, l, w), i in zip(skin, n): W[i:i + len(Q), [names.index(x) for x in l]] = w
        N = np.concatenate([geo.normals_of(k[0], k[1], geo.weld_vertices(k[0])) for k in skin]); return {'skin': motion.Moving(P, N, names, W, bones), 'faces': F}
    def put_exact_skin(self, p, f, X, skin):
        """The skin of the pack takes the place of the quick one."""
        if self._is_ready() and self.ready[0] is p and self.ready[1] == f and self.ready[2] is X: self.ready[3][1].update(self._tied_skin(skin, motion.Skeleton.of(self.skeletons()[1]))); self.exact = True; self.moving and self.draw()

    # ----- pictures
    def moving_items(self, left):
        """The same as at rest; the skin of the new outfit is the one of the pack."""
        r, ids = self.render_items(self.X, left, self.sel and self.sel[0])
        if not left:
            q = self.ready[3][1]; r.pop(); ids.pop()
            if q['skin'] is not None: r.append(renderer.RenderItem(q['skin'].P[:, :3], q['faces'], q['skin'].N, SKIN)); ids.append('skin')
        return r, ids
    def draw_moving(self):
        for v, left in ((self.v1, True), (self.v2, False)): v.display(*self.moving_items(left))
        self._show_moment()
    def _show_moment(self):
        for v, clip, ties in zip((self.v1, self.v2), self.moving, self.ready[3]):
            if v is self.v1 and not self.compare_box.isChecked(): continue
            M, _, away = clip; m = M[int(round(self.phase * (len(M) - 1)))].copy(); m[..., 3] += away; v.move([None if o.alpha <= 0 or ties[i] is None else ties[i].at(m) for o, i in zip(v.render_items, v.used_texts)])
        if self.sel:
            i = next((i for i, x in enumerate(self.v2.used_texts) if x == self.sel[0]), None)
            self.v2.point = None if i is None or self.v2.render_items[i].alpha <= 0 or self.v2.point is None else self.v2.render_items[i].P[self.sel[1]]
        self.s_move.blockSignals(True); self.s_move.setValue(round(self.phase * 1000)); self.s_move.blockSignals(False)
    def _next_picture(self):
        if self.moving is None or self.seen_at is None: return
        if self.pages.currentWidget() is not self.p_outfit: return self.to_rest()
        now = time.monotonic(); M, rate, _ = self.moving[1]; self.phase = (self.phase + min(now - self.seen_at, .2) * rate / max(len(M) - 1, 1)) % 1.; self.seen_at = now
        if self.isVisible() and not self.isMinimized(): self._show_moment()
        self.clock.start(max(8, 33 - round((time.monotonic() - now) * 1000)))
    def _to_moment(self, v):
        """The slider: the animation stops at this moment."""
        if self.moving is None: return
        self.phase = v / 1000; self.seen_at = None; self.clock.stop(); self._show_controls(); self._show_moment()
    def at_rest(self, id, v, P):
        """The clicked point, on the outfit at rest."""
        if self.moving is None: return P
        q = self.ready[3][1].get(id); return P if q is None else np.array(q.P[v, :3], float)
