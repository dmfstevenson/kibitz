# Kibitz

A chess board for Linux with Stockfish 19 looking over your shoulder. Pick your colour and it shows your three best moves, as arrows on the board and as a list with scores.

![Kibitz showing three best moves](docs/screenshot.png)

*Kibitz: to give advice while watching someone else's game.*

## What it does

- Play against Stockfish, from about 1320 Elo to full strength, or enter both sides yourself. You can switch in the middle of a game.
- See your three best moves with scores and the moves likely to follow. Click one to play it.
- Take moves back, redo them, or step through the whole game.
- Follow who is winning on the evaluation bar and graph.
- Practise the first 10 or 15 moves of an opening against Stockfish or by yourself. It explains each move, and tells you why when you leave the opening.
- Check a game for inaccuracies, mistakes and blunders, with the better move for each.
- Set up any position by dragging pieces, or paste a FEN.
- Open and save PGN files, including exports from Lichess and Chess.com. Names, comments and side lines are kept. In a file with several games, the first one opens.

Everything runs on your computer. Once Stockfish is downloaded, no internet connection is needed.

Please don't use it for help during games against other people. Chess sites ban engine use, and so do tournaments.

## Install on Arch Linux

```sh
sudo pacman -S --needed git curl pyside6 qt6-declarative qt6-svg
git clone https://github.com/dmfstevenson/kibitz.git
cd kibitz
./scripts/install.sh
```

The installer downloads the official Stockfish 19 build (about 80 MB), checks it, and adds Kibitz to your app menu. Apart from this folder it only writes to `~/.local`, `~/.config/kibitz` and `~/.cache`.

Keep the folder where it is, because the menu entry points to it. Run the installer again if you move it or after a Python upgrade.

To use another Stockfish build, set `KIBITZ_ENGINE` to its path.

## Keys

| Key | Action |
| --- | --- |
| Left, Right | Step back or forward one move |
| Home, End | First or last position |
| Ctrl+Z, Ctrl+Y | Take back, redo |
| H | Show or hide best moves |
| F | Flip the board |
| Ctrl+N | New game |
| Ctrl+O, Ctrl+S | Open or save a PGN file |
| Ctrl+V | Paste a FEN or PGN |

## Development

```sh
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest
.venv/bin/python scripts/screenshot.py
```

The design is in [docs/SPEC.md](docs/SPEC.md).

## Licence and credits

GPL-3.0, see [LICENSE](LICENSE).

- [Stockfish](https://stockfishchess.org), the engine (GPL-3.0), downloaded by the installer
- [python-chess](https://github.com/niklasf/python-chess), the rules library (GPL-3.0)
- Opening names and most practice lines from [lichess-org/chess-openings](https://github.com/lichess-org/chess-openings) (CC0)
- Chess pieces by [Colin M.L. Burnett](https://commons.wikimedia.org/wiki/User:Cburnett) (GPL-2.0 or later), exported from python-chess's `chess.svg`
