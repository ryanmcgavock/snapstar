#!/bin/sh
# Installs snapstar for the current user. Run again to update.
set -e
cd "$(dirname "$0")"
bin="$HOME/.local/bin"
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
/usr/bin/python3 -c 'import cairo, gi, PIL; gi.require_version("Gtk", "3.0"); gi.require_foreign("cairo")' || {
    echo "Missing libraries. On Mint, Ubuntu or Debian run:"
    echo "  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-pil"
    exit 1
}
mkdir -p "$bin" "$apps"
install -m 755 snapstar "$bin/snapstar"
sed "s|^Exec=.*|Exec=\"$bin/snapstar\" %f|" snapstar.desktop > "$apps/snapstar.desktop"
echo "Installed. Run: snapstar [FOLDER]"
