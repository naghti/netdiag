#!/bin/sh
set -eu
cd "$(dirname "$0")"
base="$HOME/.local"
app="$base/share/netdiag"
cfg="$HOME/.config/netdiag"
id=io.github.naghti.netdiag
icons="$base/share/icons/hicolor/scalable/apps"
mkdir -p "$base/bin" "$app" "$cfg" "$icons" "$base/share/applications"
install -m 755 netdiag askpass "$app/"
install -m 644 gui.py style.css netdiag.svg "$app/"
install -m 644 netdiag.svg "$icons/$id.svg"
if [ ! -e "$cfg/config.toml" ]; then
    install -m 600 config.example.toml "$cfg/config.toml"
fi
if [ -f "$base/bin/netdiag" ] && [ ! -L "$base/bin/netdiag" ]; then
    cp -p "$base/bin/netdiag" "$cfg/netdiag.backup-$(date +%s)"
fi
ln -sfn "$app/netdiag" "$base/bin/netdiag"
cat > "$base/share/applications/$id.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=netdiag
Comment=Диагностика сети и управление службами
Exec="$app/netdiag" gui
Icon=$id
Terminal=false
Categories=Network;
Keywords=Network;DNS;VPN;Сеть;
DESKTOP
