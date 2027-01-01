#!/usr/bin/env bash
# Set Kibitz up for the current user on Arch Linux. Does not need root.
set -euo pipefail
cd "$(dirname "$0")/.."
here=$PWD
if ! /usr/bin/python -c 'import PySide6.QtQuick, PySide6.QtQuickControls2' 2>/dev/null; then
  echo "Install Qt for Python first:  sudo pacman -S --needed pyside6 qt6-declarative qt6-svg" >&2
  exit 1
fi
/usr/bin/python -m venv --system-site-packages .venv  # also repairs it after a Python upgrade
.venv/bin/python -c 'import chess' 2>/dev/null || .venv/bin/python -m pip install -q -r requirements.txt
[ -x engine/stockfish ] || ./scripts/fetch-engine.sh
bin="$HOME/.local/bin"; data="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$bin" "$data/applications" "$data/icons/hicolor/scalable/apps"
# -P keeps Python from loading code out of the folder Kibitz is started in.
printf '#!/usr/bin/env bash\nPYTHONPATH=%q exec %q -P -m kibitz "$@"\n' "$here" "$here/.venv/bin/python" > "$bin/kibitz"
chmod +x "$bin/kibitz"
cp kibitz/assets/kibitz.svg "$data/icons/hicolor/scalable/apps/kibitz.svg"
cat > "$data/applications/kibitz.desktop" <<D
[Desktop Entry]
Type=Application
Name=Kibitz
Comment=Chess with Stockfish's best moves
Exec="$bin/kibitz" %f
Icon=kibitz
Terminal=false
Categories=Game;BoardGame;
MimeType=application/vnd.chess-pgn;
StartupWMClass=kibitz
D
echo "Done. Start Kibitz from the app menu, or run: $bin/kibitz"
