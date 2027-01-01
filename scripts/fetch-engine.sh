#!/usr/bin/env bash
# Download the official Stockfish 19 build, check it, and put it in engine/stockfish.
set -euo pipefail
cd "$(dirname "$0")/.."
case "${KIBITZ_OS:-$(uname -s)}" in
  Darwin) file=stockfish-macos-universal.tar.gz
          sum=a1f0e3bcc5a6927a11fe6fc8e54a779754645f3c2bae2cf13420fd1957adaa77 ;;
  Linux)  file=stockfish-linux-x86-64-universal.tar.gz
          sum=9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f ;;
  *) echo "No Stockfish download is set up for this system" >&2; exit 1 ;;
esac
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
curl -fL --retry 3 -o "$tmp/sf.tgz" "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/$file"
if command -v sha256sum >/dev/null; then got=$(sha256sum "$tmp/sf.tgz"); else got=$(shasum -a 256 "$tmp/sf.tgz"); fi
[ "${got%% *}" = "$sum" ] || { echo "The Stockfish download failed its checksum" >&2; exit 1; }
mkdir "$tmp/x"; tar xzf "$tmp/sf.tgz" -C "$tmp/x"
bin=$(find "$tmp/x" -type f -name 'stockfish*' -size +2000k | head -n1)
[ -n "$bin" ] || { echo "No Stockfish binary in the download" >&2; exit 1; }
mkdir -p engine; install -m755 "$bin" engine/stockfish
echo "Installed engine/stockfish"
