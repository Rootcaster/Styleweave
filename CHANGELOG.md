# Changelog

Notable changes of each published version, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the numbers follow [Semantic Versioning](https://semver.org/): new features raise the middle number, fixes raise the last one.

Patch notes in English, French and German: [releases](https://github.com/Rootcaster/Styleweave/releases).

## [Unreleased]

## [0.4.2] - 2026-12-30

### Fixed

- On Linux, the window stayed black under Wayland with an NVIDIA graphics card: the program now asks for desktop OpenGL, not OpenGL ES.
- On Linux, when the graphics driver refuses OpenGL 3.3, the program tries OpenGL 3.0, X11, then software drawing. If nothing works, a message says so.

## [0.4.1] - 2026-12-30

### Fixed

- A hairstyle that brings its own moving bones keeps its movement when it is given to another race or moved to another number. It used to become rigid.

## [0.4.0] - 2026-12-30

### Added

- “Colour eraser”, beside the colour brush: rub the hair to take the second colour off. It works on what you point at, even on the large triangles of the hairstyles of the game. It replaces the box “Take the second colour off” of the brush. Projects already saved do not change.
- “Paint bucket”: click a strand to give it the second colour whole, or to take it off. On the hairstyles of the game, whose strands are sewn together, a click often colours a larger part. The pointer becomes a bucket: the tip of the paint shows where you click.

### Fixed

- Models that hold two different addresses for their data are read like in the game, and no longer stop the program with an error (“index … is out of bounds”).
- A very dense hairstyle takes less memory, with the same result.

## [0.3.0] - 2026-12-29

### Added

- Preview colour: five colours for the hair and the highlights. The pack does not change.
- “Duplicate”, for a project.
- Open TexTools packs (`.ttmp2` and `.ttmp`), alone or in a `.zip`.
- “Open a mod folder…”.

### Fixed

- A message explains why a hairstyle whose strands were all erased cannot be exported.
- Garments of the game whose path shares its index entry with another one (“type 27491”) are read correctly, without the peak of memory.
- Changing the language saves the open project first, then opens it again.

## [0.2.0] - 2026-12-29

### Added

- Tools on the right of the preview, for each race, face or body. Hair: clear the ears, lift off the skin, move with the mouse, smooth, erase, remove a strand, move, turn, size and volume. Makeup and tattoos: move, size, turn and erase the drawing.
- Second colour of the hair (the highlights of the character): on the left or right half, from the middle down, nowhere, or inverted. A colour brush spreads it or takes it off by hand. Beads and ribbons keep their own colours.
- The races that already have the hairstyle in the mod can be changed too, without adding any.
- “Copy to the other checked ones”, for the corrections of hairstyles and makeup.
- A body below the head in the preview of the hairstyles.
- “Remove the Miqo’te ears”, checked by default: the ears, which are part of the hairstyles of the Miqo’te, do not go to the other races.
- Ears of the game for the Miqo’te who receive a hairstyle made for another race. Their material is in the pack.
- History, on the left of the workshop: click a step to go back to it, or to restore it.
- “Reuse values”: a tool can start from the values of its last correction.
- The mouse pointer becomes a brush while a brush is used.

### Changed

- The bodies of the game are now called “Vanilla”.
- The races, faces and bodies are listed below the preview: a box gives the item, a name shows it.
- “The closest one” first takes a version of the hairstyle made without these ears.

### Fixed

- The “Taken from” list was ignored, for hairstyles and makeup.
- Some hairstyles lost their pictures when they were moved to another number.

## [0.1.0] - 2026-12-28

### Added

- First version: hairstyles, makeup and tattoos of a Penumbra mod given to other races, women and men.
- Mods opened from a `.pmp`, a `.zip`, or directly from Penumbra.
- Hairstyles fitted to the head of each race, with a length setting, and moved to another number.
- Makeup carried from face to face, with a strength setting. Faces that are different on each side keep the side you choose.
- Tattoos carried from body to body (Bibo+ and its relatives, Gen3, TBSE, HR3, FluxHD, Otopop, bodies of the game), with their relief and their glow.
- 3D preview next to the original, and a pack that keeps every option of the original mod.

[Unreleased]: https://github.com/Rootcaster/Styleweave/compare/v0.4.2...HEAD
[0.4.2]: https://github.com/Rootcaster/Styleweave/releases/tag/v0.4.2
[0.4.1]: https://github.com/Rootcaster/Styleweave/releases/tag/v0.4.1
[0.4.0]: https://github.com/Rootcaster/Styleweave/releases/tag/v0.4.0
[0.3.0]: https://github.com/Rootcaster/Styleweave/releases/tag/v0.3.0
[0.2.0]: https://github.com/Rootcaster/Styleweave/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Rootcaster/Styleweave/releases/tag/v0.1.0
