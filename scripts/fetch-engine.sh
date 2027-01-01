#!/usr/bin/env bash
# Download the official Stockfish 19 build, check it, and put it in engine/stockfish.
set -euo pipefail
cd "$(dirname "$0")/.."
url=https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-linux-x86-64-universal.tar.gz
sum=9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
curl -fL --retry 3 -o "$tmp/sf.tgz" "$url"
echo "$sum  $tmp/sf.tgz" | sha256sum -c -
mkdir "$tmp/x"; tar xzf "$tmp/sf.tgz" -C "$tmp/x"
bin=$(find "$tmp/x" -type f -name 'stockfish*' -size +1M | head -n1)
[ -n "$bin" ] || { echo "No Stockfish binary in the download" >&2; exit 1; }
mkdir -p engine; install -m755 "$bin" engine/stockfish
echo "Installed engine/stockfish"
