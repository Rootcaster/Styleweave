"""3D rendering (OpenGL 3.0 or later) shared by the window and the comparison pictures."""
import ctypes
import numpy as np
from . import gl_linux, gl_windows
SOFTWARE = gl_windows.choose_renderer()          # before any import of OpenGL.GL: that is when PyOpenGL picks its library
from OpenGL import GL, contextdata
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage, QOffscreenSurface, QOpenGLContext, QSurfaceFormat
from PySide6.QtOpenGL import QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat
# PyOpenGL looks for the context through GLX; under Wayland or EGL it does not see Qt's, so hand it over
contextdata.getContext = lambda c=None: c or id(QOpenGLContext.currentContext())
VS = """in vec3 p; in vec3 n; in float m; in vec2 t;
uniform mat3 viewer; uniform vec3 centre; uniform vec2 scale; uniform vec2 dec; out vec3 N; out float M; out vec3 V; out vec2 U;
void main(){ vec3 v=viewer*(p-centre); N=viewer*n; M=m; V=v; U=t; gl_Position=vec4(v.xy*scale+dec,-v.z*.35,1); }"""
FS = """in vec3 N; in float M; in vec3 V; in vec2 U; uniform vec4 colour; uniform float selected; uniform vec3 backdrop; uniform sampler2D picture; uniform sampler2D relief; uniform float textured; out vec4 c;
void main(){ vec3 n=normalize(N); vec4 k=colour; float gloss=.12; float sharp=40.;
 if(textured>.5){ vec4 q=texture(picture,U); if(q.a<(textured>1.5?.04:.5)) discard; k=vec4(q.rgb,textured>1.5?q.a*colour.a:colour.a); vec4 r=texture(relief,U); vec2 e=r.xy*2.-1.;
  vec3 a=dFdx(V),b=dFdy(V); vec2 u=dFdx(U),w=dFdy(U); vec3 bp=cross(b,n),ap=cross(n,a); vec3 T=bp*u.x+ap*w.x,B=bp*u.y+ap*w.y; float m=max(dot(T,T),dot(B,B)); if(m>0.) n=normalize(n*sqrt(max(1.-dot(e,e),.05))+(T*e.x-B*e.y)/sqrt(m));
  gloss=mix(.45,.05,r.z); sharp=mix(70.,8.,r.z); }
 float back=n.z<0?1.:0.; n=n.z<0?-n:n; float d=.42+.45*max(dot(n,normalize(vec3(-.35,.5,.8))),0)+.16*max(dot(n,normalize(vec3(.8,-.1,.4))),0);
 float s=pow(max(dot(n,normalize(vec3(-.17,.25,1.))),0),sharp)*gloss; vec3 b=k.rgb*mix(1.,.72,back); b=mix(b,vec3(.93,.22,.16),clamp(M,0,1)*.9);
 float r=pow(1.-abs(n.z),2.5); c=vec4(b*d+s+selected*r*vec3(.35,.55,.9),k.a); }"""


def format_gl():
    f = QSurfaceFormat(); f.setRenderableType(QSurfaceFormat.OpenGL)       # otherwise Qt asks NVIDIA drivers for OpenGL ES under Wayland, which has no version 3.3
    f.setVersion(*divmod(gl_linux.LEVEL, 10)); gl_linux.LEVEL > 31 and f.setProfile(QSurfaceFormat.CoreProfile); f.setDepthBufferSize(24); f.setSamples(4); return f


class RenderItem:
    """A displayed mesh. mark: 0..1 per vertex, areas circled in red."""
    def __init__(self, P, T, N, colour, mark=None, alpha=1., selected=False, double=False, UV=None, texture=None):
        self.double = double; self.UV, self.texture = UV, texture if UV is not None else None       # texture: see textures.py
        self.P, self.T, self.N, self.colour, self.mark, self.alpha, self.selected = P, T, N, colour, mark, alpha, selected


class Painter:
    def __init__(self):
        v = (GL.glGetString(GL.GL_SHADING_LANGUAGE_VERSION) or b'1.30').split()[0].split(b'.'); v = int(v[0]) * 100 + int(v[1][:2])
        def sh(t, c):
            i = GL.glCreateShader(t); GL.glShaderSource(i, f'#version {"330 core" if v >= 330 else 130}\n' + c); GL.glCompileShader(i)      # 130: Windows software renderer, old computers
            if not GL.glGetShaderiv(i, GL.GL_COMPILE_STATUS): raise RuntimeError(str(GL.glGetShaderInfoLog(i)))
            return i
        self.prog = GL.glCreateProgram(); [GL.glAttachShader(self.prog, sh(t, c)) for t, c in ((GL.GL_VERTEX_SHADER, VS), (GL.GL_FRAGMENT_SHADER, FS))]
        for k, n in enumerate('pnmt'): GL.glBindAttribLocation(self.prog, k, n)
        GL.glLinkProgram(self.prog); self.u = {n: GL.glGetUniformLocation(self.prog, n) for n in ('viewer', 'centre', 'scale', 'dec', 'colour', 'selected', 'picture', 'relief', 'textured')}; self.batches = {}; self.pictures = {}

    def load_mod(self, entry_path, render_items):
        self.empty(entry_path); r = []; used = {id(o.texture) for o in render_items if o.texture} | {id(x[3].texture) for l in self.batches.values() for x in l if x[3].texture}
        for k in [k for k in self.pictures if k not in used]: GL.glDeleteTextures(self.pictures.pop(k)[1])
        for o in render_items:
            if not len(o.T): continue
            va = GL.glGenVertexArrays(1); b = GL.glGenBuffers(2); GL.glBindVertexArray(va)
            m = np.zeros(len(o.P)) if o.mark is None else o.mark; d = np.concatenate([o.P, o.N, np.asarray(m)[:, None], np.zeros((len(o.P), 2)) if o.UV is None else o.UV], 1).astype('f4')
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, b[0]); GL.glBufferData(GL.GL_ARRAY_BUFFER, d.nbytes, d, GL.GL_DYNAMIC_DRAW)
            i = o.T.astype('u4'); GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, b[1]); GL.glBufferData(GL.GL_ELEMENT_ARRAY_BUFFER, i.nbytes, i, GL.GL_STATIC_DRAW)
            for k, n, dec in ((0, 3, 0), (1, 3, 12), (2, 1, 24), (3, 2, 28)): GL.glEnableVertexAttribArray(k); GL.glVertexAttribPointer(k, n, GL.GL_FLOAT, False, 36, ctypes.c_void_p(dec))
            if o.texture and id(o.texture) not in self.pictures: self.pictures[id(o.texture)] = o.texture, [self._send(a, getattr(o.texture, 'edge', False)) for a in (o.texture.colour, o.texture.relief)]       # edge: nothing is repeated outside the picture
            r.append((va, b, i.size, o, d))
        GL.glBindVertexArray(0); self.batches[entry_path] = r

    def move(self, entry_path):
        """Meshes already loaded, whose points have moved."""
        for _, b, _, o, d in self.batches.get(entry_path, []): d[:, :3], d[:, 3:6] = o.P, o.N; GL.glBindBuffer(GL.GL_ARRAY_BUFFER, b[0]); GL.glBufferSubData(GL.GL_ARRAY_BUFFER, 0, d.nbytes, d)

    def _send(self, a, edge=False):
        t = int(GL.glGenTextures(1)); GL.glActiveTexture(GL.GL_TEXTURE0); GL.glBindTexture(GL.GL_TEXTURE_2D, t); GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1); GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA8, a.shape[1], a.shape[0], 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, np.ascontiguousarray(a)); GL.glGenerateMipmap(GL.GL_TEXTURE_2D)
        for k, v in ((GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR_MIPMAP_LINEAR), (GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR), (GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE if edge else GL.GL_REPEAT), (GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE if edge else GL.GL_REPEAT)): GL.glTexParameteri(GL.GL_TEXTURE_2D, k, v)
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0); GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 4); return t       # the usual value: the letters drawn by Qt rely on it

    def empty(self, entry_path):
        for va, b, *_ in self.batches.pop(entry_path, []): GL.glDeleteVertexArrays(1, [va]); GL.glDeleteBuffers(2, b)

    def draw(self, entry_path, cam, w, h):
        GL.glEnable(GL.GL_DEPTH_TEST); GL.glDisable(GL.GL_CULL_FACE); GL.glUseProgram(self.prog)
        ex, ey = cam.scale_factor(w, h); GL.glUniformMatrix3fv(self.u['viewer'], 1, True, cam.rot().astype('f4')); GL.glUniform3f(self.u['centre'], *cam.centre); GL.glUniform2f(self.u['scale'], ex, ey); GL.glUniform2f(self.u['dec'], 0, 0); GL.glUniform1i(self.u['picture'], 0); GL.glUniform1i(self.u['relief'], 1)
        for va, _, n, o, _ in sorted(self.batches.get(entry_path, []), key=lambda x: (-x[3].alpha, bool(x[3].texture and x[3].texture.see_through))):       # see-through fabric last
            if o.alpha <= 0: continue
            (GL.glEnable if o.double or o.texture and o.texture.one_sided else GL.glDisable)(GL.GL_CULL_FACE)
            see = bool(o.texture and o.texture.see_through); GL.glUniform1f(self.u['textured'], 0. if not o.texture else 2. if see else 1.)
            if o.texture:
                for k in (1, 0): GL.glActiveTexture(GL.GL_TEXTURE0 + k); GL.glBindTexture(GL.GL_TEXTURE_2D, self.pictures[id(o.texture)][1][k])
            if o.alpha < 1 or see: GL.glEnable(GL.GL_BLEND); GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
            GL.glUniform4f(self.u['colour'], *o.colour, o.alpha); GL.glUniform1f(self.u['selected'], float(o.selected)); GL.glBindVertexArray(va); GL.glDrawElements(GL.GL_TRIANGLES, n, GL.GL_UNSIGNED_INT, None); GL.glDisable(GL.GL_BLEND)
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0); GL.glBindVertexArray(0)


class Camera:
    def __init__(self, centre=(0, .45, 0), cam_height=1., yaw=0., pitch=0.): self.centre = np.array(centre, float); self.cam_height, self.yaw, self.pitch = cam_height, yaw, pitch
    def duplicate(self, **k): c = Camera(self.centre.copy(), self.cam_height, self.yaw, self.pitch); c.__dict__.update(k); return c
    def rot(self):
        a, b = np.radians(self.yaw), np.radians(self.pitch); ca, sa, cb, sb = np.cos(a), np.sin(a), np.cos(b), np.sin(b)
        return np.array([[1, 0, 0], [0, cb, -sb], [0, sb, cb]]) @ np.array([[ca, 0, -sa], [0, 1, 0], [sa, 0, ca]])
    def scale_factor(self, w, h): e = 2 / self.cam_height; return e * h / max(w, 1), e
    def project_point(self, P, w, h):
        v = (P - self.centre) @ self.rot().T; ex, ey = self.scale_factor(w, h); return np.stack([(v[:, 0] * ex + 1) * w / 2, (1 - v[:, 1] * ey) * h / 2, v[:, 2]], 1)
    def reach(self, x, y, w, h):
        ex, ey = self.scale_factor(w, h); R = self.rot(); return self.centre + np.array([(2 * x / w - 1) / ex, (1 - 2 * y / h) / ey, 2.]) @ R, -R[2]


def hit_test(P, T, o, d):
    """First triangle hit: (distance, triangle, point) or None."""
    a, e1, e2 = P[T[:, 0]], P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]; h = np.cross(d, e2); det = (e1 * h).sum(1); ok = np.abs(det) > 1e-14; f = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = o - a; u = f * (s * h).sum(1); q = np.cross(s, e1); v = f * (q @ d); t = f * (e2 * q).sum(1); ok &= (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
    if not ok.any(): return None
    i = np.flatnonzero(ok)[t[ok].argmin()]; return t[i], i, o + t[i] * d


class Studio:
    """Off-screen rendering, for thumbnails and comparisons."""
    _s = None
    @classmethod
    def shared(c):
        if c._s is None: c._s = c()
        return c._s
    def __init__(self):
        self.surf = QOffscreenSurface(); self.surf.setFormat(format_gl()); self.surf.create(); self.ctx = QOpenGLContext(); self.ctx.setFormat(format_gl())
        if not self.ctx.create() or not self.ctx.makeCurrent(self.surf): raise RuntimeError('3D display unavailable (OpenGL 3.0 required).')
        self.p = Painter()
    def image(self, render_items, cam, w=360, h=560, backdrop=(.94, .93, .91)):
        before = QOpenGLContext.currentContext(); av_s = before.surface() if before and before is not self.ctx else None
        self.ctx.makeCurrent(self.surf); f = QOpenGLFramebufferObjectFormat(); f.setAttachment(QOpenGLFramebufferObject.CombinedDepthStencil); f.setSamples(4); b = QOpenGLFramebufferObject(QSize(w, h), f); b.bind()
        GL.glViewport(0, 0, w, h); GL.glClearColor(*backdrop, 1); GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT); self.p.load_mod('x', render_items); self.p.draw('x', cam, w, h); self.p.empty('x'); b.release(); i = b.toImage().convertToFormat(QImage.Format_RGB32)
        if av_s: before.makeCurrent(av_s)
        return i
