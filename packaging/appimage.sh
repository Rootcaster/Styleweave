#!/bin/bash
# dist/styleweave -> Styleweave-x86_64.AppImage. Usage: packaging/appimage.sh appimagetool output.AppImage
set -eu
cd "$(dirname "$0")/.."; d=build/AppDir; id=io.github.rootcaster.Styleweave
rm -rf "$d"; mkdir -p "$d/usr/lib" "$d/usr/share/metainfo"; cp -r dist/styleweave "$d/usr/lib/styleweave"
cp "packaging/$id.desktop" "$d/"; cp packaging/styleweave.png "$d/$id.png"; ln -s "$id.png" "$d/.DirIcon"; cp "packaging/$id.metainfo.xml" "$d/usr/share/metainfo/$id.appdata.xml"
printf '#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/usr/lib/styleweave/styleweave" "$@"\n' > "$d/AppRun"; chmod +x "$d/AppRun"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$1" --no-appstream "$d" "$2"
