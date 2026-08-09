#!/bin/bash
# Builds streamdeck-neo-controller_<version>_all.deb from the current source tree.
set -euo pipefail

VERSION="1.0.0"
PKG="streamdeck-neo-controller"
ARCH="all"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
BUILD_ROOT="$SCRIPT_DIR/build"
TREE="$BUILD_ROOT/${PKG}_${VERSION}_${ARCH}"
OUT_DEB="$SCRIPT_DIR/${PKG}_${VERSION}_${ARCH}.deb"

rm -rf "$TREE"
mkdir -p "$TREE"

# --- App code ---
APP_DIR="$TREE/opt/$PKG"
mkdir -p "$APP_DIR"
cp "$REPO_ROOT/daemon.py" "$REPO_ROOT/configurator.py" "$APP_DIR/"
cp -r "$REPO_ROOT/deck" "$APP_DIR/"
cp -r "$REPO_ROOT/assets" "$APP_DIR/"
find "$APP_DIR" -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

# --- Vendor the StreamDeck library (pure Python; Ubuntu's package is too old
# to support the Neo) so the .deb only needs apt-available dependencies otherwise. ---
mkdir -p "$APP_DIR/vendor"
pip install --quiet --no-deps --target "$APP_DIR/vendor" streamdeck
find "$APP_DIR/vendor" -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
rm -rf "$APP_DIR"/vendor/*.dist-info

# --- Launcher wrappers ---
mkdir -p "$TREE/usr/bin"
cat > "$TREE/usr/bin/streamdeck-neo-daemon" <<EOF
#!/bin/sh
exec python3 /opt/$PKG/daemon.py "\$@"
EOF
cat > "$TREE/usr/bin/streamdeck-neo-configurator" <<EOF
#!/bin/sh
exec python3 /opt/$PKG/configurator.py "\$@"
EOF
chmod 755 "$TREE/usr/bin/streamdeck-neo-daemon" "$TREE/usr/bin/streamdeck-neo-configurator"

# --- Desktop entry (menu launcher) ---
mkdir -p "$TREE/usr/share/applications"
cat > "$TREE/usr/share/applications/streamdeck-neo-configurator.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Stream Deck Neo Configurator
Comment=Assign apps to your Stream Deck Neo's keys
Exec=streamdeck-neo-configurator
Icon=$PKG
Terminal=false
Categories=Utility;
StartupNotify=true
EOF

# --- Icon (installed into the hicolor theme so the .desktop Icon= name resolves) ---
mkdir -p "$TREE/usr/share/icons/hicolor/128x128/apps"
cp "$REPO_ROOT/assets/icon.png" "$TREE/usr/share/icons/hicolor/128x128/apps/$PKG.png"

# --- udev rule: grants the console user access to the Neo without sudo ---
mkdir -p "$TREE/usr/lib/udev/rules.d"
cat > "$TREE/usr/lib/udev/rules.d/70-$PKG.rules" <<'EOF'
SUBSYSTEM=="usb", ATTRS{idVendor}=="0fd9", ATTRS{idProduct}=="009a", TAG+="uaccess"
EOF

# --- Control files ---
mkdir -p "$TREE/DEBIAN"
cat > "$TREE/DEBIAN/control" <<EOF
Package: $PKG
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Depends: python3 (>= 3.10), python3-pil, python3-gi, gir1.2-gtk-3.0, gir1.2-xapp-1.0, python3-tk, python3-xlib, libhidapi-hidraw0, pulseaudio-utils
Maintainer: Paul163-ai <paul163-ai@users.noreply.github.com>
Homepage: https://github.com/Paul163-ai/streamdeck-neo-controller
Description: Clock, app launcher, and media control for the Elgato Stream Deck Neo
 Drives the Stream Deck Neo's lower info panel as a live clock, lets you
 assign installed applications to its 8 keys via a GUI (drag-and-drop
 reorder, rename, search picker), and adds a touch-key-accessible media
 control page (play/pause/next/previous/volume/mute) that uses the desktop's
 own on-screen display and active-player routing.
EOF

cat > "$TREE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ -x /bin/udevadm ] || [ -x /usr/bin/udevadm ]; then
    udevadm control --reload-rules || true
    udevadm trigger || true
fi
exit 0
EOF
chmod 755 "$TREE/DEBIAN/postinst"

# --- Permissions & build ---
find "$TREE" -type d -exec chmod 755 {} +
find "$TREE" -type f -not -path "*/DEBIAN/postinst" -not -path "*/usr/bin/*" -exec chmod 644 {} +

rm -f "$OUT_DEB"
dpkg-deb --build --root-owner-group "$TREE" "$OUT_DEB"
echo "Built: $OUT_DEB"
