#!/bin/sh
# Builds a package, installs it and checks that it works. Usage: tests/package.sh deb|rpm
# It installs things as root, so it is meant for a throwaway container:
#   podman run --rm -v "$PWD:/src:ro" ubuntu:24.04 sh -c "cp -r /src /w && sh /w/tests/package.sh deb"
#   podman run --rm -v "$PWD:/src:ro" fedora sh -c "cp -r /src /w && sh /w/tests/package.sh rpm"
set -e
cd "$(dirname "$0")/.."
[ -e /.dockerenv ] || [ -e /run/.containerenv ] || { echo "Run this in a container (see the top of this script)"; exit 1; }
version=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' snapstar)

echo "== Build and install"
case $1 in
    deb)
        export DEBIAN_FRONTEND=noninteractive
        apt-get update -qq
        ./package.sh deb
        apt-get install -y -qq --no-install-recommends "./dist/snapstar_${version}_all.deb" xvfb > /dev/null ;;
    rpm)
        dnf install -y -q --setopt=install_weak_deps=False rpm-build xorg-x11-server-Xvfb
        ./package.sh rpm
        dnf install -y -q --setopt=install_weak_deps=False "./dist/snapstar-$version-1.noarch.rpm" ;;
    *) echo "Usage: tests/package.sh deb|rpm"; exit 1 ;;
esac
cmp snapstar /usr/bin/snapstar

echo "== Unit tests"
/usr/bin/python3 -B -m unittest discover tests

work=$(mktemp -d)
export HOME="$work"

echo "== MCP server"
echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}' |
    timeout 20 snapstar --mcp > "$work/mcp"
cat "$work/mcp"
grep -qF "\"$version\"" "$work/mcp"

echo "== Window"
mkdir "$work/photos"
/usr/bin/python3 - "$work/photos" <<'END'
import sys
from PIL import Image
for i in range(6):
    Image.new("RGB", (900, 600), (40 * i, 90, 120)).save(f"{sys.argv[1]}/{i}.jpg")
END
Xvfb :5 -screen 0 1000x700x24 > /dev/null 2>&1 &
server=$!
sleep 2
status=0
DISPLAY=:5 timeout 10 snapstar "$work/photos" > "$work/log" 2>&1 || status=$?
kill $server
cat "$work/log"
# timeout gives 124 when it had to stop the program, so the window was still open.
# An error inside the window doesn't close it, so look for that too.
[ $status = 124 ] || { echo "The window closed by itself ($status)"; exit 1; }
if grep -q Traceback "$work/log"; then echo "The window had an error"; exit 1; fi
echo "== All good"
