#!/bin/sh
# Builds packages into dist/. Usage: ./package.sh [deb] [rpm]   (both by default)
# The version comes from VERSION in snapstar.
#
# Needs dpkg-deb for the .deb and rpmbuild for the .rpm:
#   Mint, Ubuntu, Debian:  sudo apt install dpkg rpm
#   Fedora:                sudo dnf install dpkg rpm-build
set -e
cd "$(dirname "$0")"
here=$(pwd)
version=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' snapstar)
maintainer="Ryan McGavock <1927290+ryanmcgavock@users.noreply.github.com>"
url="https://github.com/ryanmcgavock/snapstar"
summary="Import, cull, rate, tag, rotate, crop and export photos"
[ -n "$version" ] || { echo "No VERSION found in snapstar"; exit 1; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p dist

deb() {
    root="$work/deb"
    install -D -m 755 snapstar "$root/usr/bin/snapstar"
    install -D -m 644 snapstar.desktop "$root/usr/share/applications/snapstar.desktop"
    install -D -m 644 LICENSE "$root/usr/share/doc/snapstar/copyright"
    install -D -m 644 README.md "$root/usr/share/doc/snapstar/README.md"
    find "$root" -type d -exec chmod 755 {} +
    mkdir -m 755 "$root/DEBIAN"
    cat > "$root/DEBIAN/control" <<END
Package: snapstar
Version: $version
Architecture: all
Maintainer: $maintainer
Installed-Size: $(du -sk "$root/usr" | cut -f1)
Depends: python3 (>= 3.12), python3-gi, python3-gi-cairo, gir1.2-gtk-3.0, python3-pil (>= 10.2)
Recommends: gvfs
Section: graphics
Priority: optional
Homepage: $url
Description: $summary
 A small, dark, keyboard-driven photo app. Ratings, tags, rotation and
 crops are kept beside the photos, which are never changed.
 .
 Five stars, low effort.
END
    dpkg-deb --root-owner-group -Zxz --build "$root" "dist/snapstar_${version}_all.deb"
}

rpm() {
    cat > "$work/snapstar.spec" <<END
Name:       snapstar
Version:    $version
Release:    1
Summary:    $summary
License:    Unlicense
URL:        $url
BuildArch:  noarch
Requires:   python3 >= 3.12
Requires:   python3-gobject
Requires:   python3-cairo
Requires:   python3-pillow >= 10.2
Requires:   gtk3
Requires:   gobject-introspection
Recommends: gvfs

%description
A small, dark, keyboard-driven photo app. Ratings, tags, rotation and crops
are kept beside the photos, which are never changed.

Five stars, low effort.

%install
install -D -m 755 "$here/snapstar" "%{buildroot}/usr/bin/snapstar"
install -D -m 644 "$here/snapstar.desktop" "%{buildroot}/usr/share/applications/snapstar.desktop"
install -D -m 644 "$here/LICENSE" "%{buildroot}/usr/share/licenses/snapstar/LICENSE"
install -D -m 644 "$here/README.md" "%{buildroot}/usr/share/doc/snapstar/README.md"

%files
/usr/bin/snapstar
/usr/share/applications/snapstar.desktop
%license /usr/share/licenses/snapstar/LICENSE
%doc /usr/share/doc/snapstar/README.md
END
    rpmbuild -bb --define "_topdir $work/rpm" "$work/snapstar.spec"
    cp "$work"/rpm/RPMS/noarch/*.rpm dist/
}

need() {
    command -v "$1" > /dev/null || { echo "Can't build the .$2: $1 is missing (see the top of this script)"; return 1; }
}

failed=0
for kind in ${*:-deb rpm}; do
    case $kind in
        deb) if need dpkg-deb deb; then deb; else failed=1; fi ;;
        rpm) if need rpmbuild rpm; then rpm; else failed=1; fi ;;
        *) echo "Usage: ./package.sh [deb] [rpm]"; exit 1 ;;
    esac
done
ls dist
exit $failed
