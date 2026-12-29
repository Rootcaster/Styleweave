"""Check that every displayed text exists in French and German, with the same {…} fields. python check_texts.py"""
import ast, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from styleweave import dye, help_text, own, phrases, preview, races, retouch, skin
SKIP = 'texts.py', 'movement.py', 'motion.py', 'illustrations.py'       # shared files whose sentences are never shown here
from styleweave.texts import TEXTS


def used_texts():
    r = {}
    for f in sorted((Path(__file__).parent / 'styleweave').glob('*.py')):
        if f.name in SKIP: continue
        for n in ast.walk(ast.parse(f.read_text(encoding='utf-8'))):
            if not isinstance(n, ast.Call): continue
            title = getattr(n.func, 'id', getattr(n.func, 'attr', ''))
            if title in ('txt', 'label', 'make_button', 'slider', '_slider', 'ch', 'run_job', 'show_outfit', 'line', 'number', 'box', 'mm', 'record', 'change'):
                for a in [*n.args, *[k.value for k in n.keywords if k.arg == 'help_text']]:
                    for c in ([a.body, a.orelse] if isinstance(a, ast.IfExp) else [a]):
                        if isinstance(c, ast.Constant) and isinstance(c.value, str) and (title == 'txt' or len(c.value) > 2): r.setdefault(c.value, f.name)
    for l in ([x for t in retouch.TOOLS.values() for x in t], [g for k in retouch.GROUPS.values() for g in k], [n for _, n in retouch.SIDES], [n for k, n in dye.MODES if k != 'strands'], [n for _, n, *_ in preview.PALETTES], own.SAY.values(), phrases.PHRASES, races.RACES.values(), skin.LABELS.values(), [w for *_, l in skin.BODIES.values() for w in l], help_text.ABOUT, [x for g in help_text.GUIDE for x in g], ('Front', 'Back', 'Side', 'Other side', 'Women', 'Men')): [r.setdefault(x, 'tables') for x in l]
    [r.pop(x, None) for x in ('local', 'mirror', 'off', 'Styleweave', 'eyebrow', 'length', 'strength', 'phrase', 'brand', 'body_name', 'warn', 'dimension')]
    return r


if __name__ == '__main__':
    k = used_texts(); missing = [x for x in k if x not in TEXTS]; placeholders = lambda t: sorted(re.findall(r'\{(\w*)\}', t)); tags = lambda t: sorted(re.findall(r'</?\w+>', t))
    for x in missing: print('MISSING', k[x], repr(x))
    wrong = [x for x, v in TEXTS.items() if any(placeholders(x) != placeholders(t) or tags(x) != tags(t) or not t.strip() for t in v)]; too_much = [x for x in TEXTS if x not in k]
    for x in wrong: print('FIELDS', repr(x))
    for x in too_much: print('UNUSED', repr(x))
    print(len(k), 'texts,', len(missing), 'missing,', len(wrong), 'inconsistent'); sys.exit(bool(missing or wrong))
