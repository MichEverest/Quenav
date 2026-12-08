#!/usr/bin/env bash
# Installs a launcher, an autostart entry and the app icon for Quenav,
# pointing at this checkout.
#   ./install.sh            install
#   ./install.sh --remove   uninstall
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$DATA/applications"
ICONS="$DATA/icons/hicolor"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
SIZES=(128 256 512)

refresh_icon_cache() {
    if command -v gtk-update-icon-cache >/dev/null; then
        gtk-update-icon-cache -f -t -q "$ICONS" 2>/dev/null || true
    fi
}

if [[ "${1:-}" == "--remove" ]]; then
    rm -f "$APPS/quenav.desktop" "$AUTOSTART/quenav.desktop"
    for size in "${SIZES[@]}"; do
        rm -f "$ICONS/${size}x${size}/apps/quenav.png"
    done
    refresh_icon_cache
    echo "Quenav: acceso del menú, arranque automático e icono eliminados."
    exit 0
fi

mkdir -p "$APPS" "$AUTOSTART"
for size in "${SIZES[@]}"; do
    install -Dm644 "$ROOT/data/icons/quenav-$size.png" "$ICONS/${size}x${size}/apps/quenav.png"
done
refresh_icon_cache

# Exec quoting: the path may contain spaces.
sed "s|@EXEC@|python3 \"$ROOT/main.py\"|" "$ROOT/data/quenav.desktop.in" > "$APPS/quenav.desktop"
cp "$APPS/quenav.desktop" "$AUTOSTART/quenav.desktop"
chmod +x "$ROOT/main.py"

echo "Quenav instalado:"
echo "  menú:       $APPS/quenav.desktop"
echo "  autoinicio: $AUTOSTART/quenav.desktop"
echo "  icono:      $ICONS/<tamaño>/apps/quenav.png"
echo "Ábrelo desde el menú (busca \"Quenav\") o vuelve a iniciar sesión."
