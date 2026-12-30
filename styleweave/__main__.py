"""python -m styleweave [file.pmp] | --self-test"""
import argparse, os, sys


def _arguments():
    p = argparse.ArgumentParser(prog='styleweave', description='Gives the hairstyles, makeup and tattoos of FFXIV mods to every race.')
    p.add_argument('file', nargs='?', help='mod to open (.pmp or .zip)'); p.add_argument('--lang', choices=('en', 'fr', 'de')); p.add_argument('--try-display', type=int, help=argparse.SUPPRESS); p.add_argument('--self-test', action='store_true', help='check that the program is complete'); p.add_argument('--log', help='write messages to this file')
    return p.parse_args()


def main():
    for v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS'): os.environ.setdefault(v, '4')       # leave room for the computer (the game may be running)
    if getattr(sys, 'frozen', False) and sys.platform.startswith('linux'):                       # programs started from here must use the system libraries
        v = os.environ.pop('LD_LIBRARY_PATH_ORIG', None); os.environ.pop('LD_LIBRARY_PATH', None)
        if v: os.environ['LD_LIBRARY_PATH'] = v
    for n in ('stdout', 'stderr'):                                                              # Windows program without a console
        f = getattr(sys, n)
        if f is None: setattr(sys, n, open(os.devnull, 'w', encoding='utf-8'))
        elif hasattr(f, 'reconfigure'): f.reconfigure(encoding='utf-8', errors='replace')
    a = _arguments()
    if a.log: sys.stdout = sys.stderr = open(a.log, 'w', encoding='utf-8', buffering=1)
    if a.log: import faulthandler; faulthandler.enable(sys.stderr)                               # leave a trace after a hard crash
    if a.try_display: from styleweave import gl_linux; return gl_linux.try_display(a.try_display)
    if hasattr(os, 'nice'): os.nice(5)
    from styleweave import config, language
    language.choose(a.lang or config.read_data().get('language') or language.system_language())
    if a.self_test:
        from styleweave import gl_linux; from styleweave.self_check import self_check
        gl_linux.choose(); return self_check()
    if a.lang: config.remember(language=a.lang)
    from styleweave import gl_linux
    if not gl_linux.choose(): return gl_linux.explain(a.lang)
    from styleweave.interface import main as open_project
    return open_project(a.file, a.lang)


if __name__ == '__main__': sys.exit(main())
