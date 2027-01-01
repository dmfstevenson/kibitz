# Kibitz: design

A native Linux chess app built on Stockfish 19. You say which colour you play; it shows your three best moves, lets you take moves back, and can play the other side.

Stack: Python 3.11+, PySide6 (Qt 6, Qt Quick/QML), `chess` (python-chess 2.1) for rules, PGN and engine communication. No other dependencies. No network access at run time.

## Layout

    kibitz/__main__.py     entry point, command line options
    kibitz/game.py         game state, pure Python, no Qt
    kibitz/engine.py       Stockfish workers (Qt signals, Python threads)
    kibitz/review.py       evaluation maths and mistake labels, pure Python, no Qt
    kibitz/openings.py     openings to practise, pure Python, no Qt
    kibitz/opening_notes.py  the reason for each opening move
    kibitz/controller.py   the single QObject that QML talks to
    kibitz/qml/*.qml       user interface
    kibitz/assets/pieces/  wP.svg ... bK.svg
    tests/                 pytest

## game.py

`class Game`: a start position plus a list of moves and a cursor (`ply`, 0..len).

- `Game(fen: str | None = None)`: raises `ValueError` with a readable message if the FEN is invalid or `board.status() != chess.STATUS_VALID`. Stockfish 19 exits on illegal positions, so no illegal position may ever reach it.
- `board` (a copy at the cursor), `ply`, `moves` (list of chess.Move), `start_fen`
- `legal_targets(square: str) -> list[str]`
- `needs_promotion(frm, to) -> bool`
- `play(uci: str) -> str`: plays at the cursor, drops any moves after it, returns SAN. Illegal: `ValueError`, state unchanged.
- `back(n=1)`, `forward(n=1)`, `go_to(ply)`: clamp to range; moves after the cursor are kept so forward works.
- `san_list() -> list[str]`
- `result() -> tuple[str, str] | None`: for example `("1-0", "Checkmate")`; also stalemate, insufficient material, fifty-move rule, threefold repetition. Repetition needs the real move history, so rebuild the board by pushing the moves.
- `captured() -> dict`: `{"white": [...], "black": [...], "advantage": int}`; pieces each side has captured, counted from the moves played, and the material difference from White's view.
- `to_pgn(headers: dict | None = None) -> str` and classmethod `from_pgn(text: str) -> Game`: mainline only, supports SetUp/FEN headers, and ValueError if there is no game or the moves are broken (`game.errors`). The cursor ends at the last move.

## review.py

All scores are from White's point of view.

- `win_chance(cp: int | None, mate: int | None) -> float` in -1..1: `2/(1+exp(-0.00368208*cp))-1`, with cp clamped to ±1000; mate for White is 1, for Black -1.
- `label(before, after, white_moved: bool) -> str`: loss in win chance for the player who moved: >=0.3 "blunder", >=0.2 "mistake", >=0.1 "inaccuracy", otherwise "". `before` and `after` are win chances.
- `format_score(cp, mate) -> str`: "+0.35", "-1.20", "0.00", "M3", "-M2".

## engine.py

Scores in signals are always White's point of view. Each worker owns one Python daemon thread and one `chess.engine.SimpleEngine` process. Calls from the GUI return immediately. Results arrive by Qt signal (emitting a signal from a Python thread is safe; the connection is queued). Every request has an integer token and results carry it, so the controller can drop stale ones. The latest request wins: a new one stops the running search. If the engine process dies, restart it once and repeat the request; if that fails emit `failed(str)`.

- `find_engine() -> str`: `$KIBITZ_ENGINE`, then `engine/stockfish` next to the package, then `~/.local/share/kibitz/stockfish`, then `stockfish` on PATH; otherwise FileNotFoundError.
- `class Analyser(QObject)`: `updated(int token, list lines, int depth)`, `finished(int token)`, `failed(str)`. `analyse(token, board, multipv=3, seconds=20.0, depth=30)`, `stop()`, `close()`. Threads `max(1, min(6, cpu_count - 2))`, Hash 256. At most ten `updated` signals a second, and always the last one. Each line is `{"uci", "san", "pv": [san...] (max 8), "cp": int|None, "mate": int|None, "text", "depth"}`, best first. Do not emit until every line that exists has arrived; there may be fewer legal moves than `multipv`.
- `class Opponent(QObject)`: `move_ready(int token, str uci)`, `failed(str)`. `think(token, board, elo: int | None, seconds=0.8)`; `elo=None` is full strength, otherwise `UCI_LimitStrength` with `UCI_Elo` (1320 to 3190). `stop()`, `close()`.
- `class Reviewer(QObject)`: `evaluated(int token, int ply, dict line)`, `done(int token)`, `failed(str)`. `review(token, boards, depth=18)` gives the best line for each position in order. `stop()`, `close()`. For a finished position no search runs: checkmate is cp ±1000 for the winner, a draw is cp 0.

Never search a board with no legal moves.

## controller.py

`class Controller(QObject)`, set as the context property `app`. QML holds no chess logic.

Rules:
- Player colour is white or black. The board starts with the player's colour at the bottom; flipping is separate.
- Mode `engine`: Stockfish plays the other side. Mode `manual`: the user enters both sides. The switch works mid-game.
- Stockfish replies only right after the user plays a move, or after a new game, a position load or a mode switch where it is its turn. Going back and forward through moves never triggers a reply. If it is Stockfish's turn after moving back, the "Let Stockfish move" button asks for one.
- Take back: in engine mode goes back to the user's previous turn (two half-moves, or one if Stockfish has not replied yet, and that pending reply is cancelled). In manual mode goes back one half-move. Redo is the reverse.
- Analysis runs for every position so the evaluation bar is always live. Best moves (arrows and list) show only when the player's colour is to move and hints are on.
- The controller is the contract: QML reads its properties and calls its slots, and every list it gives out is plain data.
- Each position's evaluation is remembered by its FEN so the graph fills in during play. When both the position before and after a move have a depth of at least 12, label that move.
- Opening a PGN switches to manual mode, so Stockfish never adds moves to a game being studied.
- "Check game" runs Reviewer over all positions, shows progress, labels every move and remembers the better move for each.

## Practising an opening

An `Opening` belongs to one colour and has main lines (SAN), a setup (where the pieces go, in the usual order), or both. To add one, add it to `OPENINGS` and give every move a reason in `opening_notes.py`. The tests check that both are complete and that the player has one answer per position.

- While the game follows a line, the other side plays from the lines too, choosing at random where they branch. After that Stockfish plays at the chosen level. In manual mode the panel names the usual reply.
- Setup moves can be played in any order. Reviewer checks them first (depth 12), and one that would earn a label ("inaccuracy" or worse) is not suggested. Nor is one that shuts in an earlier setup move, such as e3 before Bf4.
- With hints on, the opening's move and its reason replace the best moves. With hints off, the reason appears after the move. Past the opening, the best moves come back.
- A move outside the opening pauses the game. The panel shows the opening's move and its reason, whether the move played belongs elsewhere in the opening or has a name of its own (`assets/openings.tsv`, position to name, from lichess-org/chess-openings), and how Stockfish compares the two (depth 14). A move played before the setup check is done waits for it. Then the player takes it back or plays on.
- After 10 or 15 moves each, the game stops and offers to practise again or keep playing.

## Interface

Dark modern. 1180x800 default, minimum 900x640, board always square and as big as fits.

- Colours: window #17191c, panel #1f2226, raised #282c31, hairline #343941, text #e8eaed, muted #9aa1ab, accent green #7fb069. Board light #e9edcc, dark #6f9654. Last move rgba(246,222,90,0.45), selected rgba(127,176,105,0.55), check: red radial glow.
- Best moves: first #7fb069, second #5aa9e6, third #e6a95a. Arrows match the list, with decreasing width and opacity. Hovering a row highlights its arrow; clicking it plays the move.
- Left: a slim evaluation bar (animated, score at the end of the winning side), then the board with coordinates inside the edge squares, and above and below it a player strip with captured pieces and the material lead.
- Right panel, about 380 px: header with the mode switch and strength; best moves; move list in two columns with the current move highlighted and labels coloured (inaccuracy #e6c95a "?!", mistake #e6955a "?", blunder #e05d5d "??"); evaluation graph (click to jump to a move, coloured dots for errors); bottom button bar.
- Moves by click-click and by drag. Legal targets show as dots, captures as rings. Pieces glide 160 ms. Promotion chooser over the board.
- New game dialog: colour (White, Black, Random), opponent (Stockfish, I enter both sides), strength slider 1320 to 3190 plus "Full strength".
- Position editor: piece palette, drag or click to place, double-click or right-click to remove, side to move, castling rights, FEN field with live validation, Clear and Start position buttons.
- Keys: Left/Right step, Home/End jump, Ctrl+Z take back, Ctrl+Y redo, F flip, H hints, Ctrl+N new, Ctrl+O open, Ctrl+S save, Ctrl+V paste FEN or PGN.

## Publishing rules

This repository is public. No personal names, emails, host names, home folder paths or private addresses in any file.
