#!/bin/bash
# Remove from dist/styleweave the libraries that must come from the user's system (or from the Flatpak runtime).
# Shipping old copies of them prevents recent graphics drivers and font settings from loading. Usage: packaging/slim.sh
set -eu
cd "$(dirname "$0")/../dist/styleweave/_internal"
rm -f PySide6/Qt/plugins/platformthemes/libqgtk3.so
for l in stdc++ gcc_s gbm drm expat fontconfig freetype harfbuzz fribidi graphite2 z png16 brotlicommon brotlidec \
  glib-2.0 gobject-2.0 gio-2.0 gmodule-2.0 gthread-2.0 pcre pcre2-8 mount blkid selinux uuid gcrypt gpg-error systemd cap dbus-1 bsd md \
  gtk-3 gdk-3 gdk_pixbuf-2.0 atk-1.0 atk-bridge-2.0 atspi cairo cairo-gobject pango-1.0 pangocairo-1.0 pangoft2-1.0 pixman-1 epoxy datrie thai jpeg \
  X11 X11-xcb Xau Xdmcp Xcomposite Xcursor Xdamage Xext Xfixes Xi Xinerama Xrandr Xrender; do
  rm -f "lib$l".so.*
done
