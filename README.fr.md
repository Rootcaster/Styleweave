<p align="center"><img src="styleweave/styleweave.svg" width="96" alt=""></p>

# Styleweave

[English](README.md) · **Français** · [Deutsch](README.de.md)

[Site](https://rootcaster.github.io/Styleweave/) · [Télécharger](https://github.com/Rootcaster/Styleweave/releases)

Styleweave donne **les coiffures, le maquillage et les tatouages de tes mods Final Fantasy XIV à toutes les races**, femmes et hommes. Une coiffure faite pour les Miqo’tes peut aller à une Lalafelle, un maquillage à tous les visages, un tatouage à un autre corps. Il crée un nouveau pack Penumbra (`.pmp`). Pas besoin de Blender ni de connaissances en 3D.

> [!WARNING]
> **Encore en développement, avec des bugs.** Regarde le résultat dans le jeu avant de l’utiliser.
>
> Si quelque chose s’affiche mal, [envoie-moi le lien du mod](https://github.com/Rootcaster/Styleweave/issues/new?template=mod.yml). Donne le lien de sa page, pas le fichier.

## Ce qu’il te faut

- Final Fantasy XIV et [Penumbra](https://github.com/xivdev/Penumbra).
- Un **mod avec une coiffure, un maquillage ou un tatouage** : un fichier `.pmp`, `.ttmp2` ou `.zip`, ou un mod déjà installé dans Penumbra.
- Pour les tatouages : le corps pour lequel le mod est fait et celui que tu veux, tous deux installés dans Penumbra. Les corps Vanilla, ceux du jeu, sont toujours là.

Styleweave ne contient aucun mod, aucun corps et aucun fichier du jeu.

## Installer

Télécharge la dernière version sur la [page des versions](https://github.com/Rootcaster/Styleweave/releases/latest) :

| Système | Fichier |
|---|---|
| Windows | `Styleweave.exe` |
| Linux | `Styleweave-x86_64.AppImage` ou `Styleweave.flatpak` |

Le programme Windows n’est pas signé : SmartScreen peut afficher un avertissement.

## Convertir un mod

1. **Premier lancement.** Vérifie les deux dossiers trouvés par Styleweave : tes mods Penumbra et le jeu.
2. **Ouvre un mod.** À gauche, Styleweave liste ce qu’il contient.
3. **Coche les races, les visages ou les corps** qui doivent aussi l’avoir. Pour une coiffure, tu peux aussi modifier les races qui l’ont déjà, sans en ajouter.
4. **Regarde le résultat.** L’original est à gauche, la nouvelle version à droite. Retouche-le si besoin avec les outils de droite : dégage les cheveux des oreilles, ou déplace, agrandis, tourne et efface un maquillage ou un tatouage.
5. **Exporte le pack** et importe-le dans Penumbra. Active-le à la place du mod d’origine. Donne à un tatouage une priorité plus haute qu’à ton corps.

## Réglages

- **Coiffures** : longueur sous le menton, pour les races cochées. La **seconde couleur**, celle des mèches de ton personnage, se place sur une moitié, du milieu aux pointes, ou au pinceau. Une gomme en enlève, et un pot de peinture colore une mèche entière en un clic. En jeu, active les mèches. Tu peux aussi donner un autre numéro à la coiffure, par exemple quand deux mods utilisent le même.
- **Maquillage et tatouages** : intensité du dessin. Seul le dessin est repris, le nouveau visage ou corps garde donc sa propre peau ; une case permet de prendre toute la peau du mod.
- **Les tatouages qui brillent** gardent leur lueur sur le nouveau corps.

Tu peux tout annuler, et tes projets s’enregistrent tout seuls.

## Corps pour les tatouages

- **Femmes** : Bibo+ et les corps qui partagent sa peau (YAB+, Rue+, Tre+, LavaBod+…), Gen3 (Pythia, Tight & Firm…), corps Vanilla.
- **Hommes** : TBSE, HR3, corps Vanilla.
- **Lalafells** : FluxHD, Otopop, corps Vanilla.

## Limites

- Les corps et les visages du jeu sont identiques des deux côtés. Un tatouage prévu pour un seul côté apparaît des deux, et un maquillage différent de chaque côté n’en garde qu’un : tu choisis lequel.
- Un maquillage ne brille pas, un tatouage sur le pelage d’un Hrothgar non plus.
- Certaines mèches peuvent ne plus bouger toutes seules quand une race n’a pas leurs os dans le jeu. Styleweave te le dit.
- Les peintures de visage marchent déjà pour toutes les races : elles sont gardées telles quelles.
- Les réglages annexes des mods TexTools (fichiers `.meta` d’un `.ttmp2`) ne sont pas repris. S’il manque quelque chose, importe le mod dans Penumbra et ouvre-le depuis là.

Le mod d’origine n’est jamais modifié, et un pack existant n’est jamais écrasé. Tout se passe sur ton ordinateur. Aucun de tes fichiers n’en sort. Une fois par jour, Styleweave demande à GitHub s’il existe une nouvelle version : tu peux le désactiver dans les réglages. Le Flatpak n’a pas accès à internet, il ne le demande donc jamais.

## Lancer depuis le code source

Python 3.12 ou plus récent :

```bash
pip install -r requirements.txt
python -m styleweave
```

Ce qui change à chaque version : [CHANGELOG.md](CHANGELOG.md) (en anglais).

## Respecter les auteurs

Le pack contient les fichiers du mod d’origine. Garde-le pour toi, sauf si son auteur autorise le partage.

## Transparence

Styleweave est fait en vibe coding, avec Claude.

## Licence

[MIT](LICENSE), © 2026 RootCaster. Python, NumPy, PyOpenGL, Pillow et Qt for Python (LGPL) ont chacun leur licence.

Projet de fan, sans lien avec Square Enix, Penumbra ou les auteurs des mods. FINAL FANTASY XIV © SQUARE ENIX.
