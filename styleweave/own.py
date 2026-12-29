"""What is particular to this program: its colours, its measures and its sentences. The names below are read by the files shared with the other programs of the series."""
ZOOM = .12, 3.       # height of the picture, closest and farthest
VIEW = 0., 1., 1.       # 3D views: height of the centre, height of the picture, size of the original compared with the result
BRUSHES = 'smooth', 'erase', 'dye', 'undye'; BRUSH = 3.; TOOLS = {}; TIME = 1., 1.       # tools that follow the mouse
SHAPE_KEYS = True       # keep the spare vertices with which the game flattens the hair below a hat
PALETTE = ('#1f150b', '#342516', '#94622b', '#dbb188')       # window, fields, selection, outline of the boxes
BONES = 'c0201', 'c0201'
SAY = dict(       # sentences of the window that are not the same in every program
    setup='Give the hairstyles, the makeup and the tattoos of your mods to every race, women and men. To do it, the program reads the files of the game and the bodies installed in Penumbra. Nothing leaves your computer.',
    mods_folder='<b>Your Penumbra mod folder</b> (it contains your mods and your bodies)',
    read_bodies='Save and continue',
    home='‹  Library',
    delete_pack='Delete the created pack…',
    delete_hint='Only the pack created by Styleweave. The original mod is never touched.',
    removed='The original mod and the packs already created stay on your computer.',
    trash='They go to the trash. The original mod, the project in this list and what is already installed in Penumbra are not touched.',
    textures='Textures', start='Starting point', advice='Tools',
    no_projects='Your projects will appear here after your first mod.', resume='Resume a project', edit='{n} change', edits='{n} changes',
    created='<b>{pack}</b> is ready.<br><br>1. Import it into Penumbra.<br>2. Enable it instead of the original mod.<br>3. Give a tattoo a higher priority than your body.<br><br>Try it in game before sharing it with its author’s permission.',
)
