"""Animations in the outfit page: the outfit walks, sits or dances beside the original, to see what comes through before trying it in game.

The points, the weights and the skin are those of the pack. A click stops nothing: it selects the part under the mouse. A tool, on the other hand, works on the outfit at rest."""
import struct
from .widgets import *
from . import motion, sqpack, worn

ADVICE = own.SAY.get('advice', 'If something comes through, click on it: the part is selected. Then choose a tool.')


class ClipLoader(QThread):
    """Read one animation at a time, leaving the workshop available."""
    def __init__(self, parent, skeletons):
        super().__init__(parent)
        self.skeletons = skeletons

    def run(self):
        for _, name, animation in motion.MOVES:
            for skeleton in self.skeletons:
                if self.isInterruptionRequested():
                    return
                try:
                    skeleton.play(name, animation)
                except Exception:
                    # Selecting a missing clip still uses the normal error dialog.
                    continue


class Movement:
    binding_base = None       # what the bones carry, computed for one state of the outfit: the start of a quick update
    moving = None       # what follows the bones, while an animation is shown
    ready = None       # (outfit, shape, points, what the preparation gave, edits) of the last one
    exact = False       # its skin is the one of the pack, without what nobody sees at rest
    resume = False       # play again after the current work
    said = ''       # advice of the page before the animation
    move_job = None       # preparation under way behind the window
    rough = False       # self.ready comes from a quick update: the weights of the pack are on their way
    awaiting = False       # the animation starts once the preparation is over
    not_carried = None       # points for which the preparation failed

    # ----- filled by each program
    def skeletons(self): return own.BONES       # races whose bones carry the original and the new outfit
    def worn(self, s, shape_name, X, quick): return worn.worn(s, shape_name, X, quick)       # with {part: (points, names of the bones, weights)}, [(points, triangles, names, weights) of the skin], is this skin the one of the pack

    def _movement_line(self):
        self.c_move = QComboBox(); self.c_move.addItem(txt('At rest'), None); [self.c_move.addItem(txt(t), (f, n)) for t, f, n in motion.MOVES]; self.c_move.setAccessibleName(txt('Animation')); self.c_move.setToolTip(txt('Animations of the game, read on your computer. The game also makes long fabric, hair and chest sway: this is not shown.')); self.c_move.setMaxVisibleItems(20)
        self.b_move = make_button('▶', self.play_or_pause); self.b_move.setObjectName('play'); self.b_move.setFixedWidth(46); self.b_move.setAccessibleName(txt('Play or pause')); self.b_move.setToolTip(txt('Play or pause'))
        self.s_move = QSlider(Qt.Horizontal); self.s_move.setRange(0, 1000); self.s_move.setAccessibleName(txt('Moment of the animation')); self.s_move.setToolTip(txt('Moment of the animation')); self.s_move.setMinimumWidth(80)
        self.clock = QTimer(self); self.clock.setSingleShot(True); self.clock.timeout.connect(self._next_picture); self.move_wait = QTimer(self); self.move_wait.setSingleShot(True); self.move_wait.setInterval(600); self.move_wait.timeout.connect(self.follow_moves); self.phase = 0.; self.seen_at = None
        self.c_move.activated.connect(lambda _: self.choose_move()); self.s_move.valueChanged.connect(self._to_moment); self.l_move = label('Animation', '', False); self._show_controls(); return row(self.l_move, self.c_move, self.b_move, self.s_move)
    def _show_controls(self): on = self.c_move.currentData() is not None; self.b_move.setEnabled(on); self.s_move.setEnabled(self.moving is not None); self.b_move.setText('❚❚' if self.moving and self.seen_at is not None else '▶'); self._say_state()
    def _say_state(self): self.l_move.setText(txt('Preparing the animation…' if self.awaiting or self.moving is not None and self.rough else 'Animation'))

    def choose_move(self):
        self.phase = 0.
        if self.c_move.currentData() is None: self.show_rest(); self.s_move.setValue(0); self.p and hasattr(self, 'X') and self.mode(keep=True); return
        self.start_moving()
    def play_or_pause(self):
        if self.moving is None: return self.start_moving()
        self.seen_at = None if self.seen_at is not None else time.monotonic(); self._show_controls(); self.seen_at is not None and self.clock.start(0)
    def to_rest(self):
        """Back to the outfit at rest, on which the tools work. The chosen animation stays in the list, ready to be played again."""
        was = self.moving is not None; self.awaiting = False; self.moving = None; self.seen_at = None; self.clock.stop(); self._show_controls()
        if was and self.sel and hasattr(self, 'X') and self.v2.point is not None: self.v2.point = np.array(self.X[self.sel[0]][self.sel[1]])
        if was and self.l_info.text() == txt(ADVICE): self.l_info.setText(self.said)       # what the page said before the animation
    def show_rest(self):
        """Back to rest, on the screen too: otherwise the outfit and its skin would stay in the last pose until the next change."""
        self.to_rest(); self.p and hasattr(self, 'X') and self.draw()
    def forget_moves(self):
        self.binding_base = self.ready = self.not_carried = None
        self.resume_paused = self.resume = self.exact = self.rough = False
        self.stop_moves()
        self.move_wait.stop()
        self.to_rest()
        self.c_move.setCurrentIndex(0)
        self.phase = 0.
        self._show_controls()

    def _is_ready(self): return self.ready is not None and self.ready[0] is self.p and self.ready[1] == self.shape_name() and self.ready[2] is self.X and self.ready[4] == self.p.edits[:self.p.pos]
    def locate_game(self):
        if not sqpack.ROOT:
            game = config.read_data().get('game_dir') or config.guess_folders()[1]
            sqpack.ROOT = str(game).rstrip('/\\') + '/game/sqpack/ffxiv/'

    def remember_outfit(self, shape, points, bindings):
        # Keep a single shape, even when a project has many body sizes.
        self.binding_base = self.p.T, shape, points, bindings, self.p.edits[:self.p.pos]

    def needs_bindings(self, shape):
        base = self.binding_base
        if base is None or base[0] is not self.p.T or base[1] != shape:
            return True
        edits = base[4]
        current = self.p.edits[:self.p.pos]
        common = 0
        for before, after in zip(edits, current):
            if before != after:
                break
            common += 1
        return any(op.get('tool') in ('hide_skin', 'layer_fit')
                   for history in (edits, current) for op in history[common:])

    def refit_outfit(self, shape, points):
        """Quick update for corrections that only move vertices: the weights stay those of the former points. The pack may give others, near the hands above all: follow_moves() brings them."""
        from copy import copy
        if self.needs_bindings(shape):
            return None
        _, _, base, (left, right, exact), _ = self.binding_base
        result = right.copy()
        for part in self.p.T.part_list:
            key = part.id
            if points[key] is base[key] or np.array_equal(points[key], base[key]):
                continue
            tie = copy(right[key])
            if len(tie.P) != len(points[key]):
                return None
            tie.P = tie.P.copy()
            tie.P[:, :3] = points[key]
            tie.N = geo.normals_of(points[key], part.T, part.fabric.w).astype('f4')
            result[key] = tie
        return left, result, exact

    def warm_clips(self):
        self.locate_game()
        skeletons = tuple(motion.Skeleton.of(race) for race in dict.fromkeys(self.skeletons()))
        loader = getattr(self, 'clip_loader', None)
        if loader is not None:
            if loader.skeletons == skeletons and not loader.isInterruptionRequested():
                return
            loader.requestInterruption()
            loader.wait()
            loader.deleteLater()
        for race in list(motion.Skeleton.known):
            if race not in self.skeletons():
                del motion.Skeleton.known[race]
        self.clip_loader = ClipLoader(self, skeletons)
        self.clip_loader.start(QThread.LowPriority)

    def play_clips(self, clips):
        self.moving = clips
        self.seen_at = None if getattr(self, 'resume_paused', False) else time.monotonic()
        self.resume_paused = False
        self.draw()
        self._show_controls()
        if self.seen_at is not None:
            self.clock.start(0)
        self.follow_moves()
        self.follow_skin()

    # ----- the bones follow the corrections, behind the window
    def _carry(self, r, done):
        self.remember_outfit(self.shape_name(), self.X, r)
        self.ready = self.p, self.shape_name(), self.X, r, done
        self.exact = r[2]
        self.rough = False
    def follow_moves(self):
        """Compute what the bones carry without holding back the window. Any other work stops it, and it starts again after a short rest. After a correction, only for an animation that is shown."""
        if not self.p or self.closing or not hasattr(self, 'X') or self.pages.currentWidget() is not self.p_outfit or self.computed is None or self.computed[0] is not self.p: return       # refresh() calls again
        f, X = self.shape_name(), self.X
        if self._is_ready() and (not self.rough or self.moving is None and not self.awaiting) or self.not_carried is X and not self.awaiting: return
        if self.skin_job and (self.awaiting or self.moving is not None): self.skin_job.cancelled = True       # the user is looking at the animation: it comes first
        if self.busy or self.move_job or self.skin_job or self.stroke or self.computed[1] != f or self.skin_rests(): self.move_wait.start(); return
        from copy import copy
        p, races = self.p, self.skeletons(); done = p.edits[:p.pos]; s = p.frozen() if hasattr(p, 'frozen') else copy(p); s.edits = list(p.edits)
        if hasattr(p, 'cache'): s.cache = dict(p.cache)       # nothing of an abandoned correction goes back to the outfit
        def prepare(d): self.locate_game(); return getattr(geo, 'interruptible', lambda tick, f: f())(d.tick, lambda: self._followers(s, f, X, races, True))
        t = self.move_job = Job(prepare, True)
        def same(): return p is self.p and X is self.X and f == self.shape_name() and done == p.edits[:p.pos]
        def ended(r=None):
            if self.move_job is not t: return
            self.move_job = None
            if self.closing: self.jobs or self.close(); return
            if r is not None and same():
                self._carry(r, done)
                if self.moving is not None: self.draw()
                self._show_controls()
            if self.awaiting and self._is_ready(): self.awaiting = False; self.start_moving(); return
            self.follow_moves()
            self.follow_skin()
        def failed(m, d):
            if self.move_job is not t: return
            if not same() or self.closing: return ended()
            self.not_carried = X
            if self.awaiting: self.awaiting = False; self.l_info.setText(self.said); self.c_move.setCurrentIndex(0); self.show_rest(); self.show_error(m, d)
            ended()
        t.completed.connect(ended); t.stopped.connect(ended); t.failed.connect(failed); self._guard = getattr(self, '_guard', [])[-6:] + [t]; t.start(QThread.LowPriority)
    def stop_moves(self):
        """Give way to other work. Returns what must be over before it starts: both use the same outfit."""
        if self.move_job: self.move_job.cancelled = True; self.move_wait.start()
        return self.move_job

    def loaded_clips(self):
        """The chosen animation for both outfits, if it has already been read."""
        move = self.c_move.currentData()
        known = [motion.Skeleton.known.get(race) for race in self.skeletons()]
        if move is None or any(k is None or tuple(move) not in k.clips for k in known):
            return None
        return [k.clips[tuple(move)] for k in known]

    def reuse_move(self):
        """Go on at once with what is already known. False if something is missing."""
        clips = self.loaded_clips()
        if clips is None or not self._is_ready():
            return False
        self.play_clips(clips)
        return True

    def start_moving(self):
        """Asked by the user, or after a computation that stopped the animation."""
        move = self.c_move.currentData()
        if move is None or not self.p or not hasattr(self, 'X') or self.busy: return self._show_controls()
        if self.moving is None and not self.awaiting and self.l_info.text() != txt(ADVICE): self.said = self.l_info.text()
        if self.reuse_move():
            self.l_info.setText(txt(ADVICE)); return
        if self.loaded_clips() is not None:       # only the outfit is missing
            self.moving = None; self.clock.stop(); self.awaiting = True; self._show_controls(); self.follow_moves(); return
        def prepare(d):
            self.locate_game()
            try: return [motion.Skeleton.of(r).play(*move) for r in self.skeletons()]
            except (OSError, ValueError, KeyError, IndexError, StopIteration, struct.error) as e: raise ValueError(txt('This animation could not be read. Check the game folder in the settings.')) from e
        def completed(r):
            self.l_info.setText(self.said)
            if self.c_move.currentData() == move: self.start_moving()
        def failed(m, d): self.l_info.setText(self.said); self.c_move.setCurrentIndex(0); self.show_rest(); self.show_error(m, d)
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
        r, ids = self.render_items(self.tmp or self.X, left, self.sel and self.sel[0])
        if not left:
            q = self.ready[3][1]; r.pop(); ids.pop()
            if q['skin'] is not None: r.append(renderer.RenderItem(q['skin'].P[:, :3], q['faces'], q['skin'].N, SKIN)); ids.append('skin')
        return r, ids
    def draw_moving(self):
        for v, left in ((self.v1, True), (self.v2, False)): v.display(*self.moving_items(left))
        self.rest_normals = [o.N for o in self.v2.render_items]       # the views replace them at each picture
        self._show_moment()
    def _show_moment(self):
        for v, clip, ties in zip((self.v1, self.v2), self.moving, self.ready[3]):
            if v is self.v1 and not self.compare_box.isChecked(): continue
            if v is self.v2 and self.tmp is not None:
                from copy import copy
                ties = ties.copy()
                for item, key, N in zip(v.render_items, v.used_texts, self.rest_normals):
                    if key in self.tmp and ties[key] is not None:
                        tie = copy(ties[key])
                        tie.P = np.c_[self.tmp[key], np.ones(len(self.tmp[key]))].astype('f4')
                        tie.N = N
                        ties[key] = tie
            M, _, away = clip; m = M[int(round(self.phase * (len(M) - 1)))].copy(); m[..., 3] += away; v.move([None if o.alpha <= 0 or ties[i] is None else ties[i].at(m) for o, i in zip(v.render_items, v.used_texts)])
        if self.sel:
            i = next((i for i, x in enumerate(self.v2.used_texts) if x == self.sel[0]), None)
            self.v2.point = None if i is None or self.v2.render_items[i].alpha <= 0 or self.v2.point is None else self.v2.render_items[i].P[self.sel[1]]
        self.s_move.blockSignals(True); self.s_move.setValue(round(self.phase * 1000)); self.s_move.blockSignals(False)
    def _next_picture(self):
        if self.moving is None or self.seen_at is None: return
        if self.pages.currentWidget() is not self.p_outfit: return self.show_rest()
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
    def drag_at_rest(self, id, v, dep):
        """A move seen on the screen, as it has to be made on the outfit at rest: the bones turn it back into what was seen."""
        q = self.ready[3][1].get(id) if self.moving is not None else None
        if q is None: return dep
        M = self.moving[1][0]; return np.linalg.pinv(np.einsum('b,bij->ij', q.W[v], M[int(round(self.phase * (len(M) - 1)))][q.bones, :, :3]).astype(float)) @ dep
