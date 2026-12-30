"""Linux: find a way of drawing in 3D that works on this computer, before the window opens. A small separate program tries each one, so that a driver that crashes takes nothing with it."""
import os, subprocess, sys
from pathlib import Path
MODE = None                     # name of the way chosen, None before the choice
LEVEL = 33                      # OpenGL version to ask for: 33, or 30 for older graphics cards
MESA = '/usr/share/glvnd/egl_vendor.d/50_mesa.json', '/etc/glvnd/egl_vendor.d/50_mesa.json', '/usr/lib/x86_64-linux-gnu/GL/glvnd/egl_vendor.d/50_mesa.json'


def _ways():
    """(name, OpenGL version, environment), best first."""
    e = os.environ; l = [('graphics card', {})]
    if e.get('WAYLAND_DISPLAY') and e.get('DISPLAY') and 'QT_QPA_PLATFORM' not in e: l.append(('graphics card, X11', {'QT_QPA_PLATFORM': 'xcb', 'PYOPENGL_PLATFORM': 'glx'}))
    mesa = {'LIBGL_ALWAYS_SOFTWARE': '1', '__GLX_VENDOR_LIBRARY_NAME': 'mesa'}; f = next((f for f in MESA if Path(f).exists()), None)
    if f: mesa['__EGL_VENDOR_LIBRARY_FILENAMES'] = f
    l += [('software', mesa)] + [('software, X11', {**mesa, **v}) for n, v in l[1:]]
    return [(n, level, v) for n, v in l for level in (33, 30)]


def _command(level): return [sys.executable, *([] if getattr(sys, 'frozen', False) else ['-m', __package__]), '--try-display', str(level)]


def choose():
    """Call before the first use of Qt. Returns False if nothing works."""
    global MODE, LEVEL
    if not sys.platform.startswith('linux') or os.environ.get('QT_QPA_PLATFORM') in ('offscreen', 'minimal') or not (os.environ.get('WAYLAND_DISPLAY') or os.environ.get('DISPLAY')): return True
    root = None if getattr(sys, 'frozen', False) else str(Path(__file__).parent.parent)
    for name, level, more in _ways():
        try: r = subprocess.run(_command(level), env={**os.environ, **more}, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20); said = r.stdout.decode('utf-8', 'replace').strip().splitlines(); ok = r.returncode == 0 and said and said[-1].startswith('display ok')
        except OSError: return True                    # the small program itself cannot start: this says nothing about the display
        except subprocess.TimeoutExpired: ok = False
        if ok: MODE, LEVEL = name, level; os.environ.update(more); print(f'3D display: {name}, OpenGL {level / 10} asked, {said[-1][11:]}', file=sys.stderr); return True
        print(f'3D display: {name}, OpenGL {level / 10}: refused', file=sys.stderr)
    return False


def try_display(level):
    """In the small program: draws a triangle in a real view and in a picture, without showing a window. 0 if it is there."""
    global LEVEL
    LEVEL = level
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QSurfaceFormat
    from PySide6.QtWidgets import QApplication
    from . import renderer
    from .viewer import Viewer
    QSurfaceFormat.setDefaultFormat(renderer.format_gl()); a = QApplication(sys.argv[:1])
    P = np.array([[-1., -1, 0], [1, -1, 0], [0, 1, 0]]); item = renderer.RenderItem(P, np.array([[0, 1, 2]]), np.tile([0., 0, 1], (3, 1)), (1, 0, 0), double=False); cam = renderer.Camera((0, 0, 0), 3.)
    v = Viewer('', cam); v.setAttribute(Qt.WA_DontShowOnScreen); v.resize(64, 64); v.display([item], ['x']); v.show(); a.processEvents(); seen = v.grabFramebuffer()
    red = lambda i, n: not i.isNull() and i.pixelColor(i.width() // 2, i.height() // 2).red() > 1.5 * i.pixelColor(i.width() // 2, i.height() // 2).blue() and i.pixelColor(1, 1) != i.pixelColor(i.width() // 2, i.height() // 2)
    if not v.isValid() or v.painter is None or not red(seen, 'view'): return 1
    if not red(renderer.Studio.shared().image([item], cam, 64, 64), 'picture'): return 1
    from OpenGL import GL
    if level < 32:       # below 3.2, Qt draws the window without a vertex array: some drivers refuse that, and the whole window would stay black
        GL.glBindVertexArray(0); b = GL.glGenBuffers(1); GL.glBindBuffer(GL.GL_ARRAY_BUFFER, b)
        try: GL.glVertexAttribPointer(0, 3, GL.GL_FLOAT, False, 0, None)
        except GL.GLError: return 1
        if GL.glGetError(): return 1
    print('display ok', GL.glGetString(GL.GL_VERSION).decode(), '·', GL.glGetString(GL.GL_RENDERER).decode(), flush=True); os._exit(0)       # nothing to save, and some drivers crash on the way out


def explain(lang=None):
    """Nothing can draw in 3D: say so in a window, which does not need it."""
    from PySide6.QtWidgets import QApplication, QMessageBox
    from . import config, language
    from .language import txt
    a = QApplication.instance() or QApplication(sys.argv[:1]); language.choose(lang or config.read_data().get('language') or language.system_language())
    t = txt('The 3D display does not start on this computer: the graphics driver is missing, too old or badly installed. Update or reinstall it, together with Mesa, then try again.'); print(t, file=sys.stderr); QMessageBox.critical(None, own_name(), t); return 1


def own_name(): return __package__.capitalize()
