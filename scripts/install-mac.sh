#!/usr/bin/env bash
# Set Kibitz up for the current user on macOS. Does not need an administrator.
set -euo pipefail
cd "$(dirname "$0")/.."
here=$PWD
python=""
for name in python3.14 python3.13 python3.12 python3.11 python3; do
  for dir in "" /opt/homebrew/bin/ /usr/local/bin/; do
    if "$dir$name" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then python="$dir$name"; break 2; fi
  done
done
[ -n "$python" ] || { echo "Kibitz needs Python 3.11 or newer. Install it with:  brew install python" >&2; exit 1; }
"$python" -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt PySide6-Essentials
[ -x engine/stockfish ] || ./scripts/fetch-engine.sh
app="$HOME/Applications/Kibitz.app/Contents"
mkdir -p "$app/MacOS" "$app/Resources"
# -P keeps Python from loading code out of the folder Kibitz is started in.
printf '#!/bin/bash\nexport PYTHONPATH=%q\nexec %q -P -m kibitz "$@"\n' "$here" "$here/.venv/bin/python" > "$app/MacOS/kibitz"
chmod +x "$app/MacOS/kibitz"
cp kibitz/assets/kibitz.icns "$app/Resources/kibitz.icns"
cat > "$app/Info.plist" <<'P'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Kibitz</string>
<key>CFBundleIdentifier</key><string>io.github.dmfstevenson.kibitz</string>
<key>CFBundleExecutable</key><string>kibitz</string>
<key>CFBundleIconFile</key><string>kibitz</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
P
touch "$HOME/Applications/Kibitz.app"  # makes Finder reload the icon
echo "Done. Kibitz is in the Applications folder inside your home folder."
