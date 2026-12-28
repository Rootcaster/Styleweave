"""3D view: rotate, zoom, click a spot, drag the fabric with the mouse."""
import numpy as np
from OpenGL import GL
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from . import own, renderer
BACKDROP = (.177, .184, .235)


RUB = 'smooth_brush', *own.BRUSHES       # brushes that follow the mouse on the fabric
class Viewer(QOpenGLWidget):
    spot_clicked = Signal(str, int, object); moved = Signal(); pulled = Signal(object, object, bool); rubbed = Signal(object, bool)
    def __init__(self, heading, cam, ratio=1.):
        super().__init__(); self.heading, self.cam, self.k = heading, cam, ratio; self.render_items = []; self.used_texts = []; self.fresh = self.shifted = False; self.painter = None; self.point = None; self.brush = None; self.grip = None; self.initial = None; self.setMinimumSize(260, 380); self.setCursor(Qt.OpenHandCursor)
    def display(self, render_items, used_texts): self.render_items, self.used_texts, self.fresh = render_items, used_texts, True; self.update()
    def move(self, places):
        """New points and normals of each displayed mesh, None for those that stay where they are."""
        for o, k in zip(self.render_items, places):
            if k is not None: o.P, o.N = k
        self.shifted = True; self.update()
    def camera(self): return self.cam.duplicate(centre=self.cam.centre * self.k, cam_height=self.seen_height() * self.k)
    def seen_height(self): return max(self.cam.cam_height, getattr(self.cam, 'whole', 0.) * self.height() / max(self.width(), 1))       # whole: width to keep in the picture, however narrow, until the wheel is used
    def initializeGL(self): self.painter = renderer.Painter(); self.fresh = True
    def paintGL(self):
        d = self.devicePixelRatioF(); w, h = int(self.width() * d), int(self.height() * d); GL.glViewport(0, 0, w, h); GL.glClearColor(*BACKDROP, 1); GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        if self.fresh: self.painter.load_mod('v', self.render_items)
        elif self.shifted: self.painter.move('v')
        self.fresh = self.shifted = False
        self.painter.draw('v', self.camera(), w, h); GL.glDisable(GL.GL_DEPTH_TEST); GL.glDisable(GL.GL_CULL_FACE); GL.glUseProgram(0)
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing); f = QFont(self.font()); f.setBold(True); q.setFont(f); q.setPen(QColor('#deddf6')); q.drawText(14, 26, self.heading)
        if self.point is not None: x, y, _ = self.camera().project_point(np.array([self.point]), self.width(), self.height())[0]; q.setPen(QPen(Qt.white, 5)); q.drawEllipse(QPointF(x, y), 6, 6); q.setPen(QPen(QColor('#2563b8'), 3)); q.drawEllipse(QPointF(x, y), 6, 6)
        q.end()
    def aim(self, pos):
        """Part, vertex and point under the mouse."""
        o, d = self.camera().reach(pos.x(), pos.y(), self.width(), self.height()); b = None
        for ob, entry_path in zip(self.render_items, self.used_texts):
            if ob.alpha < .5 or not len(ob.T): continue
            r = renderer.hit_test(ob.P, ob.T, o, d)
            if r and (b is None or r[0] < b[0]): t = ob.T[r[1]]; b = (r[0], entry_path, int(t[np.linalg.norm(ob.P[t] - r[2], axis=1).argmin()]), r[2])
        return b[1:] if b else None
    def mousePressEvent(self, e):
        self.initial = self.grip = e.position(); self.grabbing = None
        if self.brush and e.button() == Qt.LeftButton:
            v = self.aim(e.position())
            if v and v[0] != 'skin': self.grabbing = v; self.brush in RUB and self.rubbed.emit(v, False)
    def mouseMoveEvent(self, e):
        if self.grip is None: return
        p = e.position(); d = p - self.grip
        if getattr(self, 'grabbing', None):
            if self.brush in RUB: v = self.aim(p); v and v[0] == self.grabbing[0] and self.rubbed.emit(v, False)
            else: self.pulled.emit(self.grabbing, self._world(p - self.initial), False)
            self.grip = p; return
        if e.buttons() & Qt.LeftButton: self.cam.yaw += d.x() * .5; self.cam.pitch = float(np.clip(self.cam.pitch + d.y() * .4, -80, 80))
        else: self.cam.centre = self.cam.centre - self._world(d) / self.k
        self.grip = p; self.moved.emit()
    def _world(self, d): e = self.camera().cam_height / self.height(); return np.array([d.x() * e, -d.y() * e, 0.]) @ self.cam.rot()
    def mouseReleaseEvent(self, e):
        if self.initial is not None:
            d = e.position() - self.initial
            if getattr(self, 'grabbing', None): self.rubbed.emit(None, True) if self.brush in RUB else self.pulled.emit(self.grabbing, self._world(d), True)
            elif d.manhattanLength() < 5 and e.button() == Qt.LeftButton:
                v = self.aim(e.position())
                if v: self.spot_clicked.emit(*v)
        self.initial = self.grip = None; self.grabbing = None
    def wheelEvent(self, e): self.cam.cam_height, self.cam.whole = float(np.clip(self.seen_height() * .9 ** (e.angleDelta().y() / 120), *own.ZOOM)), 0.; self.moved.emit()
