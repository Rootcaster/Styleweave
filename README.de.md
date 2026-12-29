<p align="center"><img src="styleweave/styleweave.svg" width="96" alt=""></p>

# Styleweave

[English](README.md) · [Français](README.fr.md) · **Deutsch**

[Website](https://rootcaster.github.io/Styleweave/) · [Herunterladen](https://github.com/Rootcaster/Styleweave/releases)

Styleweave gibt **die Frisuren, das Make-up und die Tattoos deiner Final-Fantasy-XIV-Mods an jedes Volk weiter**, Frauen und Männer. Eine Frisur für Miqo’te passt dann auch einer Lalafell, ein Make-up jedem Gesicht, ein Tattoo einem anderen Körper. Es erstellt ein neues Penumbra-Paket (`.pmp`). Du brauchst weder Blender noch 3D-Kenntnisse.

> [!WARNING]
> **Noch in Entwicklung, mit Fehlern.** Sieh dir das Ergebnis im Spiel an, bevor du es benutzt.
>
> Wenn etwas falsch aussieht, [schick mir den Link zum Mod](https://github.com/Rootcaster/Styleweave/issues/new?template=mod.yml). Gib den Link zu seiner Seite an, nicht die Datei.

## Was du brauchst

- Final Fantasy XIV und [Penumbra](https://github.com/xivdev/Penumbra).
- Einen **Mod mit einer Frisur, einem Make-up oder einem Tattoo**: eine `.pmp`-, `.ttmp2`- oder `.zip`-Datei oder einen Mod, der schon in Penumbra installiert ist.
- Für Tattoos: den Körper, für den der Mod gemacht ist, und den gewünschten Körper, beide in Penumbra installiert. Die Vanilla-Körper, also die des Spiels, sind immer da.

Styleweave enthält keinen Mod, keinen Körper und keine Spieldatei.

## Installieren

Lade die neueste Version von der [Release-Seite](https://github.com/Rootcaster/Styleweave/releases/latest) herunter:

| System | Datei |
|---|---|
| Windows | `Styleweave.exe` |
| Linux | `Styleweave-x86_64.AppImage` oder `Styleweave.flatpak` |

Das Windows-Programm ist nicht signiert: SmartScreen zeigt eventuell eine Warnung.

## Einen Mod umwandeln

1. **Erster Start.** Prüfe die beiden Ordner, die Styleweave gefunden hat: deine Penumbra-Mods und das Spiel.
2. **Öffne einen Mod.** Links zeigt Styleweave, was er enthält.
3. **Hak die Völker, Gesichter oder Körper an**, die es auch bekommen sollen. Bei einer Frisur kannst du auch die Völker ändern, die sie schon haben, ohne neue hinzuzufügen.
4. **Sieh dir das Ergebnis an.** Links das Original, rechts die neue Version. Pass es bei Bedarf mit den Werkzeugen rechts an: Leg Ohren frei, oder verschieb, vergrößere, dreh und radiere Make-up und Tattoos.
5. **Exportiere das Paket** und importiere es in Penumbra. Aktiviere es anstelle des ursprünglichen Mods. Gib einem Tattoo eine höhere Priorität als deinem Körper.

## Einstellungen

- **Frisuren**: Länge unterhalb des Kinns, für die angehakten Völker. Die **zweite Farbe**, die der Strähnchen deines Charakters, kommt auf eine Hälfte, von der Mitte abwärts oder mit dem Pinsel dorthin, wo du willst. Ein Radierer entfernt sie, und ein Farbeimer färbt eine ganze Strähne mit einem Klick. Schalte im Spiel die Strähnchen ein. Du kannst der Frisur auch eine andere Nummer geben, zum Beispiel wenn zwei Mods dieselbe benutzen.
- **Make-up und Tattoos**: Stärke der Zeichnung. Nur die Zeichnung wird übernommen, das neue Gesicht oder der neue Körper behält also seine eigene Haut; mit einem Häkchen übernimmst du die ganze Haut des Mods.
- **Leuchtende Tattoos** leuchten auch auf dem neuen Körper.

Alles lässt sich rückgängig machen, und deine Projekte werden von selbst gespeichert.

## Körper für Tattoos

- **Frauen**: Bibo+ und Körper mit derselben Haut (YAB+, Rue+, Tre+, LavaBod+…), Gen3 (Pythia, Tight & Firm…), Vanilla-Körper.
- **Männer**: TBSE, HR3, Vanilla-Körper.
- **Lalafell**: FluxHD, Otopop, Vanilla-Körper.

## Grenzen

- Die Körper und Gesichter des Spiels sind auf beiden Seiten gleich. Ein Tattoo für nur eine Seite erscheint auf beiden, und ein Make-up, das auf jeder Seite anders ist, behält nur eine: Du wählst, welche.
- Ein Make-up leuchtet nicht, ein Tattoo auf dem Fell der Hrothgar auch nicht.
- Manche Strähnen bewegen sich vielleicht nicht mehr von selbst, wenn einem Volk ihre Knochen im Spiel fehlen. Styleweave sagt es dir.
- Gesichtsbemalungen funktionieren schon für jedes Volk: Sie bleiben, wie sie sind.
- Die Zusatzeinstellungen von TexTools-Mods (`.meta`-Dateien in einer `.ttmp2`) werden nicht übernommen. Wenn etwas fehlt, importiere den Mod in Penumbra und öffne ihn von dort.

Der ursprüngliche Mod wird nie verändert, und ein vorhandenes Paket wird nie überschrieben. Alles läuft auf deinem Computer. Keine deiner Dateien verlässt ihn. Einmal am Tag fragt Styleweave bei GitHub nach einer neuen Version: Das kannst du in den Einstellungen abschalten. Das Flatpak hat keinen Internetzugang und fragt deshalb nie.

## Aus dem Quellcode starten

Python 3.12 oder neuer:

```bash
pip install -r requirements.txt
python -m styleweave
```

Was sich in jeder Version ändert: [CHANGELOG.md](CHANGELOG.md) (auf Englisch).

## Respekt vor den Autoren

Das Paket enthält die Dateien des ursprünglichen Mods. Behalte es für dich, außer sein Autor erlaubt das Teilen.

## Transparenz

Styleweave entsteht durch Vibe Coding, mit Claude.

## Lizenz

[MIT](LICENSE), © 2026 RootCaster. Python, NumPy, PyOpenGL, Pillow und Qt for Python (LGPL) haben jeweils eine eigene Lizenz.

Fanprojekt, nicht verbunden mit Square Enix, Penumbra oder den Autoren der Mods. FINAL FANTASY XIV © SQUARE ENIX.
