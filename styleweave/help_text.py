"""One-page guide, in the order of the work."""
from .language import txt
GUIDE = (
    ('Which mod to open', 'Styleweave reads .pmp, .ttmp2 and .zip files, and the mods already installed in Penumbra. It finds their hairstyles, their makeup (skin of the face) and their tattoos (skin of the body).',
     'For tattoos, the body the mod is made for and the one you want must both be installed in Penumbra. Only the bodies found there are listed.'),
    ('Choosing the races', 'Below the preview, check the races, faces or bodies that should also get it. Women and men can share everything.', 'For a hairstyle, you can also change the races already in the mod, without adding any.',
     'Click a name to see it. The original is on the left, the result on the right. Drag with the left button to turn, use the wheel to come closer.'),
    ('Correcting the result', 'The tools on the right change what you see in the result, for this race, face or body only. Undo brings back the step before.',
     'Hair: Clear the ears and Lift off the skin act by themselves. The other tools move, smooth or remove strands. Makeup and tattoos: move, resize, turn or erase the drawing.'),
    ('Hairstyles', '“Replaces” moves the hairstyle to another number, for example when two mods use the same one.',
     '“Length” changes the hair below the chin, for the races you checked. 100 % is the usual length for each race.',
     '“Second colour” places the highlights of your character: on one half, or on the lower part. The colour brush then adds some by hand, and the colour eraser takes some off. The paint bucket colours a whole strand in one click; on the hairstyles of the game, it is often a larger part.'),
    ('Makeup and tattoos', 'Only what is drawn on the skin is taken: the new face or body keeps its own skin. Check “All the skin of the mod” to take everything.',
     '“Strength” makes the drawing lighter.'),
    ('Good to know', 'The Vanilla skin is the same on both sides: a tattoo made for one side appears on both. The other bodies do not have this limit.',
     'Some strands may stop moving on their own when a race does not have their bones in the game. The program tells you when the pack is created.',
     'Styleweave never changes the original mod and never replaces a pack. Your projects are saved by themselves.',
     'The packs contain the files of the original mod: ask its author before sharing them.'))


def guide(): return '<h2>Styleweave</h2>' + ''.join('<h3>' + txt(t) + '</h3>' + ''.join('<p>' + txt(l) + '</p>' for l in lines) for t, *lines in GUIDE)
def about(): return ''.join('<p>' + txt(line) + '</p>' for line in ABOUT)


ABOUT = ('Hairstyles, makeup and tattoos of your mods, for every race.', 'Everything stays on your computer. Check the result in game before using the pack.', 'Open source · MIT license')
