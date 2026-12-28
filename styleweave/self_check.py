"""Quick test of the installed program, without any game file: texts, computation, window and 3D."""
import sys, time, traceback


def self_check():
    n = 0
    def step(title, f):
        nonlocal n; t = time.time()
        try: r = f(); print('OK ', title, r if r is not None else '', f'{time.time() - t:.1f}s')
        except Exception as e: print('FAIL', title, type(e).__name__, e); traceback.print_exc(file=sys.stdout); n += 1
    from . import config, help_text, language
    def texts():
        av = language.code(); language.MISSING.clear()
        for c in language.LANGUAGES: language.choose(c); assert len(help_text.guide()) > 1500 and len(help_text.about()) > 100
        language.choose(av); assert not language.MISSING, language.MISSING; return len(language.TEXTS)
    def picture():
        import numpy as np
        from . import tex, textures
        y, x = np.mgrid[0:64, 0:64]; a = np.stack([x * 4, y * 4, 255 - x * 2, np.full_like(x, 255)], -1).astype('u1'); b = np.asarray(textures.decode(tex.tex(a), 4096)); assert np.abs(b.astype(int) - a).mean() < 4, 'BC7'; return a.shape
    def main_window():
        from PySide6.QtWidgets import QApplication
        from . import interface
        a = QApplication.instance() or interface.application(); a.main_window = f = interface.MainWindow(); f.show(); a.processEvents(); assert not a.windowIcon().pixmap(32, 32).isNull(), 'icon'; return a.platformName()
    def new_versions(): from . import updates; return f"{updates._context().cert_store_stats()['x509_ca']} certificates"
    def view():
        import numpy as np
        from OpenGL import GL
        from . import renderer
        P = np.array([[-.1, -.1, 0], [.1, -.1, 0], [0, .1, 0.]]); i = renderer.Studio.shared().image([renderer.RenderItem(P, np.array([[0, 1, 2]]), np.tile([0, 0, 1.], (3, 1)), (.9, .2, .2))], renderer.Camera((0, 0, 0), .4), 64, 64, (1, 1, 1)); assert i.pixelColor(32, 34) != i.pixelColor(2, 2); return f'OpenGL {GL.glGetString(GL.GL_VERSION).decode()}' + (', software' if renderer.SOFTWARE else '')
    print('Styleweave', config.VERSION, sys.version.split()[0], sys.platform)
    step('texts', texts); step('picture', picture); step('main_window', main_window); step('updates', new_versions); step('3D', view); return 1 if n else 0
