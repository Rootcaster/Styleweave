"""One-page guide, in the order of the work."""
from .language import txt
GUIDE = (
    ('Which mod to open', 'Styleweave reads .pmp and .zip files, and the mods already installed in Penumbra. It finds their hairstyles, their makeup (skin of the face) and their tattoos (skin of the body).',
     'For tattoos, the body the mod is made for and the one you want must both be installed in Penumbra. Only the bodies found there are listed.'),
    ('Choosing the races', 'On the right, check the races, faces or bodies that should also get it. Women and men can share everything. Those that already have it in the mod are not listed.',
     'Click a line to see it. The original is on the left, the result on the right. Drag with the left button to turn, use the wheel to come closer.'),
    ('Hairstyles', '“Replaces” moves the hairstyle to another number, for example when two mods use the same one.',
     '“Length” changes the hair below the chin, only for the races you add. 100 % is the usual length for each race.'),
    ('Makeup and tattoos', 'Only what is drawn on the skin is taken: the new face or body keeps its own skin. Check “All the skin of the mod” to take everything.',
     '“Strength” makes the drawing lighter.'),
    ('Good to know', 'The skin of the game is the same on both sides: a tattoo made for one side appears on both. The other bodies do not have this limit.',
     'Some strands may stop moving on their own when a race does not have their bones in the game. The program tells you when the pack is created.',
     'Styleweave never changes the original mod and never replaces a pack. Your projects are saved by themselves.',
     'The packs contain the files of the original mod: ask its author before sharing them.'))


def guide(): return '<h2>Styleweave</h2>' + ''.join('<h3>' + txt(t) + '</h3>' + ''.join('<p>' + txt(l) + '</p>' for l in lines) for t, *lines in GUIDE)
def about(): return ''.join('<p>' + txt(line) + '</p>' for line in ABOUT)


ABOUT = ('Hairstyles, makeup and tattoos of your mods, for every race.', 'Everything stays on your computer. Check the result in game before using the pack.', 'Open source · MIT license')
