"""Windows: if the graphics card does not provide OpenGL 3.3, use the software renderer shipped with Qt (slower, but it works)."""
import ctypes, os, sys
from ctypes import wintypes as w
from pathlib import Path


class _Format(ctypes.Structure):
    _fields_ = [('dimension', w.WORD), ('version', w.WORD), ('options', w.DWORD), ('type', ctypes.c_ubyte), ('bits', ctypes.c_ubyte), ('rest', ctypes.c_ubyte * 13), ('z', ctypes.c_ubyte), ('fine', ctypes.c_ubyte * 16)]


def version():
    """OpenGL version offered by the driver, read from an invisible window. (0, 0) if nothing works."""
    U, G, O = ctypes.WinDLL('user32'), ctypes.WinDLL('gdi32'), ctypes.WinDLL('opengl32'); H = ctypes.c_void_p
    for f, r, a in ((U.CreateWindowExW, H, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [H] * 4), (U.GetDC, H, [H]), (U.ReleaseDC, ctypes.c_int, [H, H]), (U.DestroyWindow, w.BOOL, [H]), (G.ChoosePixelFormat, ctypes.c_int, [H, H]), (G.SetPixelFormat, w.BOOL, [H, ctypes.c_int, H]), (O.wglCreateContext, H, [H]), (O.wglMakeCurrent, w.BOOL, [H, H]), (O.wglDeleteContext, w.BOOL, [H]), (O.glGetString, ctypes.c_char_p, [ctypes.c_uint])): f.restype = r; f.argtypes = a
    h = U.CreateWindowExW(0, 'STATIC', '', 0, 0, 0, 8, 8, None, None, None, None); d = U.GetDC(h); c = None
    try:
        p = _Format(); p.dimension = ctypes.sizeof(p); p.version = 1; p.options = 0x4 | 0x20 | 0x1; p.bits = 32; p.z = 24          # window, OpenGL, double buffer
        n = G.ChoosePixelFormat(d, ctypes.byref(p))
        if not n or not G.SetPixelFormat(d, n, ctypes.byref(p)): return 0, 0
        c = O.wglCreateContext(d)
        if not c or not O.wglMakeCurrent(d, c): return 0, 0
        v = (O.glGetString(0x1F02) or b'0.0').split()[0].split(b'.'); return int(v[0]), int(v[1])
    except (ValueError, IndexError): return 0, 0
    finally:
        O.wglMakeCurrent(None, None); c and O.wglDeleteContext(c); U.ReleaseDC(h, d); U.DestroyWindow(h)


def choose_renderer():
    """Call before the first use of OpenGL. Returns True if the software renderer was chosen."""
    if sys.platform != 'win32': return False
    if os.environ.get('QT_OPENGL') != 'software' and version() >= (3, 3): return False
    import PySide6
    f = next((x for x in (Path(PySide6.__file__).parent / 'opengl32sw.dll', Path(getattr(sys, '_MEIPASS', '.')) / 'PySide6' / 'opengl32sw.dll', Path(getattr(sys, '_MEIPASS', '.')) / 'opengl32sw.dll') if x.exists()), None)
    if f is None: return False
    os.environ['QT_OPENGL'] = 'software'; os.environ['QT_OPENGL_DLL'] = str(f)
    from OpenGL import platform
    platform.PLATFORM.GL = ctypes.WinDLL(str(f)); return True
