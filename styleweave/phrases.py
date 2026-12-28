"""One short sentence under the name of the program, another one at each launch."""
import random
from . import config
PHRASES = ('One look, every race', 'New head, same attitude', 'Ink travels well', 'Every face deserves its glitter', 'Glamour is the real endgame')
_now = None


def phrase():
    """The same one until the program is closed, never the one of the previous launch."""
    global _now
    if _now is None:
        _now = random.choice([p for p in PHRASES if p != config.read_data().get('phrase')])
        try: config.write_data(phrase=_now)
        except OSError: pass
    return _now
