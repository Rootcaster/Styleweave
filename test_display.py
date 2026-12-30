"""3D display: the right kind of OpenGL is asked for, and a refusal leads to another way instead of a black window."""
import subprocess, unittest
from unittest.mock import patch
from PySide6.QtGui import QSurfaceFormat
from styleweave import gl_linux, renderer


class Display(unittest.TestCase):
    def choose(self, answer, **env):
        """The ways tried, and what was chosen. answer: function of (OpenGL version, environment)."""
        tried = []
        def run(c, env, **k):
            v = int(c[-1]); tried.append((v, env.get('QT_QPA_PLATFORM'), env.get('LIBGL_ALWAYS_SOFTWARE'))); ok = answer(v, env); return subprocess.CompletedProcess(c, 0 if ok else 1, b'display ok 4.6' if ok else b'')
        with patch.dict('os.environ', env, clear=True), patch.object(gl_linux.sys, 'platform', 'linux'), patch.object(gl_linux.subprocess, 'run', run), patch.object(gl_linux, 'MODE', None), patch.object(gl_linux, 'LEVEL', 33), patch('sys.stderr'):
            return gl_linux.choose(), gl_linux.MODE, gl_linux.LEVEL, tried

    def test_desktop_opengl_is_asked_for(self):
        """Without this, Qt asks NVIDIA drivers for OpenGL ES 3.3 under Wayland: it does not exist, and the window stays black."""
        f = renderer.format_gl(); self.assertEqual(f.renderableType(), QSurfaceFormat.OpenGL); self.assertEqual((f.majorVersion(), f.minorVersion(), f.profile()), (3, 3, QSurfaceFormat.CoreProfile))
        with patch.object(gl_linux, 'LEVEL', 30): f = renderer.format_gl(); self.assertEqual((f.renderableType(), f.majorVersion(), f.minorVersion(), f.profile()), (QSurfaceFormat.OpenGL, 3, 0, QSurfaceFormat.NoProfile))

    def test_ways_in_order(self):
        w = dict(WAYLAND_DISPLAY='w', DISPLAY=':0')
        self.assertEqual(self.choose(lambda v, e: True, **w), (True, 'graphics card', 33, [(33, None, None)]))
        self.assertEqual(self.choose(lambda v, e: v == 30, **w)[1:3], ('graphics card', 30))
        self.assertEqual(self.choose(lambda v, e: 'QT_QPA_PLATFORM' in e, **w)[1:3], ('graphics card, X11', 33))
        r = self.choose(lambda v, e: 'LIBGL_ALWAYS_SOFTWARE' in e, **w); self.assertEqual(r[1:3], ('software', 33)); self.assertEqual(len(r[3]), 5)
        self.assertEqual(self.choose(lambda v, e: False, **w)[:2], (False, None))
        self.assertNotIn('xcb', [x[1] for x in self.choose(lambda v, e: False, DISPLAY=':0')[3]])

    def test_nothing_to_try(self):
        """No screen, or a small program that cannot start: the program opens as before."""
        for e in ({}, dict(DISPLAY=':0', QT_QPA_PLATFORM='offscreen')): self.assertEqual(self.choose(lambda v, e: False, **e)[::3], (True, []))
        def broken(v, e): raise OSError
        self.assertTrue(self.choose(broken, DISPLAY=':0')[0])


if __name__ == '__main__': unittest.main()
