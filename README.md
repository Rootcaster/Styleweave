<p align="center"><img src="styleweave/styleweave.svg" width="96" alt=""></p>

# Styleweave

**English** · [Français](README.fr.md) · [Deutsch](README.de.md)

[Website](https://rootcaster.github.io/Styleweave/) · [Download](https://github.com/Rootcaster/Styleweave/releases)

Styleweave gives **the hairstyles, makeup and tattoos of your Final Fantasy XIV mods to every race**, women and men. A hairstyle made for Miqo’te can go to a Lalafell, a makeup to every face, a tattoo to another body. It creates a new Penumbra pack (`.pmp`). You do not need Blender or any 3D knowledge.

> [!WARNING]
> **Still in development, with bugs.** Look at the result in the game before using it.
>
> If something looks wrong, [send me the link to the mod](https://github.com/Rootcaster/Styleweave/issues/new?template=mod.yml). Give the link to its page, not the file.

## What you need

- Final Fantasy XIV and [Penumbra](https://github.com/xivdev/Penumbra).
- A **mod with a hairstyle, a makeup or a tattoo**: a `.pmp`, `.ttmp2` or `.zip` file, or a mod already installed in Penumbra.
- For tattoos: the body the mod is made for and the one you want, both installed in Penumbra. The Vanilla bodies, those of the game, are always there.

Styleweave contains no mod, no body and no game file.

## Install

Download the latest version from the [releases page](https://github.com/Rootcaster/Styleweave/releases/latest):

| System | File |
|---|---|
| Windows | `Styleweave.exe` |
| Linux | `Styleweave-x86_64.AppImage` or `Styleweave.flatpak` |

The Windows program is not signed, so SmartScreen may warn you.

## Convert a mod

1. **First start.** Check the two folders Styleweave found: your Penumbra mods and the game.
2. **Open a mod.** On the left, Styleweave lists what it contains.
3. **Check the races, faces or bodies** that should also get it. For a hairstyle, you can also change the races that already have it, without adding any.
4. **Look at the result.** The original is on the left, the new version on the right. Correct it with the tools on the right if needed: move the hair out of the ears, or move, resize, turn and erase a makeup or a tattoo.
5. **Export the pack** and import it into Penumbra. Enable it instead of the original mod. Give a tattoo a higher priority than your body.

## Settings

- **Hairstyles**: length below the chin, for the races you check. The **second colour**, the one of your character’s highlights, goes on one half, from the middle down, or where you paint it with a brush. An eraser takes it off, and a paint bucket colours a whole strand in one click. In the game, switch on the highlights. You can also move the hairstyle to another number, for example when two mods use the same one.
- **Makeup and tattoos**: strength of the drawing. Only the drawing is taken, so the new face or body keeps its own skin; a box takes all the skin of the mod instead.
- **Tattoos that glow** keep their glow on the new body.

You can undo everything, and your projects are saved by themselves.

## Bodies for tattoos

- **Women**: Bibo+ and the bodies that share its skin (YAB+, Rue+, Tre+, LavaBod+…), Gen3 (Pythia, Tight & Firm…), Vanilla body.
- **Men**: TBSE, HR3, Vanilla body.
- **Lalafell**: FluxHD, Otopop, Vanilla body.

## Limits

- The bodies and the faces of the game are the same on both sides. A tattoo made for one side appears on both, and a makeup that is different on each side keeps only one: you choose which.
- A makeup does not glow, and neither does a tattoo on Hrothgar fur.
- Some strands of hair may stop moving on their own when a race does not have their bones in the game. Styleweave tells you.
- Face paints already work for every race: they are kept as they are.
- The extra settings of TexTools mods (`.meta` files in a `.ttmp2`) are not kept. If something is missing, import the mod into Penumbra and open it from there.

The original mod is never changed, and an existing pack is never overwritten. Everything runs on your computer. None of your files leave it. Once a day, Styleweave asks GitHub whether there is a new version: you can turn this off in the settings. The Flatpak has no internet access, so it never asks.

## Run from source

Python 3.12 or newer:

```bash
pip install -r requirements.txt
python -m styleweave
```

What changed in each version: [CHANGELOG.md](CHANGELOG.md).

## Respect the authors

The pack contains the files of the original mod. Keep it for yourself, unless its author allows sharing.

## Transparency

Styleweave is made by vibe coding, with Claude.

## Licence

[MIT](LICENSE), © 2026 RootCaster. Python, NumPy, PyOpenGL, Pillow and Qt for Python (LGPL) each have their own licence.

Fan project, not affiliated with Square Enix, Penumbra or the authors of the mods. FINAL FANTASY XIV © SQUARE ENIX.
