import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts
import "."

ApplicationWindow {
    id: win
    width: 1180; height: 800
    minimumWidth: 900; minimumHeight: 640
    visible: true
    title: "Kibitz"
    color: Theme.window
    property alias newGame: newGameDialog
    property alias editor: positionEditor
    property alias board: board
    readonly property bool idle: !newGameDialog.visible && !positionEditor.visible

    Shortcut { sequence: "Left"; enabled: win.idle; onActivated: app.stepBack() }
    Shortcut { sequence: "Right"; enabled: win.idle; onActivated: app.stepForward() }
    Shortcut { sequence: "Home"; enabled: win.idle; onActivated: app.goTo(0) }
    Shortcut { sequence: "End"; enabled: win.idle; onActivated: app.goTo(app.moves.length) }
    Shortcut { sequence: "Ctrl+Z"; enabled: win.idle; onActivated: app.takeBack() }
    Shortcut { sequences: ["Ctrl+Y", "Ctrl+Shift+Z"]; enabled: win.idle; onActivated: app.redo() }
    Shortcut { sequence: "F"; enabled: win.idle; onActivated: app.flip() }
    Shortcut { sequence: "H"; enabled: win.idle; onActivated: app.setHints(!app.hints) }
    Shortcut { sequence: "Ctrl+N"; enabled: win.idle; onActivated: newGameDialog.open() }
    Shortcut { sequence: "Ctrl+O"; enabled: win.idle; onActivated: openDialog.open() }
    Shortcut { sequence: "Ctrl+S"; enabled: win.idle; onActivated: saveDialog.open() }
    Shortcut { sequence: "Ctrl+V"; enabled: win.idle; onActivated: app.paste() }
    Connections { target: app; function onMessage(kind, text) { toast.show(kind, text) } }

    FileDialog { id: openDialog; title: "Open a game"; nameFilters: ["Chess games (*.pgn)", "All files (*)"]; onAccepted: app.openFile(selectedFile) }
    FileDialog { id: saveDialog; title: "Save the game"; fileMode: FileDialog.SaveFile; defaultSuffix: "pgn"; nameFilters: ["Chess games (*.pgn)"]; onAccepted: app.saveFile(selectedFile) }
    NewGameDialog { id: newGameDialog }
    PositionEditor { id: positionEditor }

    Item {
        id: left
        anchors { left: parent.left; top: parent.top; bottom: parent.bottom; right: side.left; margins: 16 }
        readonly property real boardSize: Math.floor(Math.min(width - 34, height - 64) / 8) * 8
        Item {
            id: play
            anchors.centerIn: parent
            width: left.boardSize + 34; height: left.boardSize + 64
            PlayerStrip { x: 34; width: left.boardSize; height: 26; colour: app.flipped ? "white" : "black" }
            EvalBar { y: 32; width: 26; height: left.boardSize }
            Board { id: board; x: 34; y: 32; width: left.boardSize; height: left.boardSize }
            PlayerStrip { x: 34; y: left.boardSize + 38; width: left.boardSize; height: 26; colour: app.flipped ? "black" : "white" }
        }
        Toast { id: toast; z: 10; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 90 }
    }

    Rectangle {
        id: side
        anchors { right: parent.right; top: parent.top; bottom: parent.bottom }
        width: win.width < 1080 ? 340 : 380
        color: Theme.panel
        ColumnLayout {
            anchors { fill: parent; margins: 16 }
            spacing: 12
            RowLayout {
                spacing: 6
                Btn { Layout.fillWidth: true; text: "New game"; primary: true; tip: "New game (Ctrl+N)"; onClicked: newGameDialog.open() }
                Btn { text: "Set up"; tip: "Set up a position"; onClicked: positionEditor.open() }
                Btn { text: "Open"; tip: "Open a PGN game (Ctrl+O), or paste one with Ctrl+V"; onClicked: openDialog.open() }
                Btn { text: "Save"; tip: "Save this game (Ctrl+S)"; enabled: app.moves.length > 0; onClicked: saveDialog.open() }
            }
            Segmented {
                Layout.fillWidth: true
                options: [{ value: "engine", label: "Stockfish plays" }, { value: "manual", label: "I enter both sides" }]
                value: app.mode
                onPicked: v => app.setMode(v)
            }
            Strength {
                Layout.fillWidth: true; Layout.preferredHeight: 20
                visible: app.mode === "engine"
                elo: app.elo
                onPicked: v => app.setElo(v)
            }
            BestMoves { id: best; Layout.fillWidth: true }
            MoveList { Layout.fillWidth: true; Layout.fillHeight: true }
            Item {
                Layout.fillWidth: true; Layout.preferredHeight: 72
                EvalGraph { anchors.fill: parent }
                Rectangle {
                    visible: app.reviewing
                    anchors { left: parent.left; bottom: parent.bottom }
                    height: 3; radius: 2; color: Theme.accent; width: parent.width * app.reviewProgress
                }
            }
            RowLayout {
                spacing: 6
                Btn { Layout.preferredWidth: 42; text: "|◀"; size: 11; tip: "First position (Home)"; enabled: app.canBack; onClicked: app.goTo(0) }
                Btn { Layout.preferredWidth: 42; text: "◀"; size: 11; tip: "Back one move (Left)"; enabled: app.canBack; onClicked: app.stepBack() }
                Btn { Layout.preferredWidth: 42; text: "▶"; size: 11; tip: "Forward one move (Right)"; enabled: app.canForward; onClicked: app.stepForward() }
                Btn { Layout.preferredWidth: 42; text: "▶|"; size: 11; tip: "Last position (End)"; enabled: app.canForward; onClicked: app.goTo(app.moves.length) }
                Btn {
                    Layout.fillWidth: true
                    text: app.reviewing ? "Stop checking" : "Check game"
                    tip: "Find the mistakes in the whole game"
                    enabled: app.moves.length > 0
                    onClicked: app.reviewing ? app.cancelCheck() : app.checkGame()
                }
            }
            RowLayout {
                spacing: 6
                Btn { Layout.fillWidth: true; Layout.preferredWidth: 3; text: "Take back"; tip: "Take back your last move (Ctrl+Z)"; enabled: app.canTakeBack; onClicked: app.takeBack() }
                Btn { Layout.fillWidth: true; Layout.preferredWidth: 2; text: "Redo"; tip: "Redo (Ctrl+Y)"; enabled: app.canRedo; onClicked: app.redo() }
                Btn { Layout.fillWidth: true; Layout.preferredWidth: 2; text: "Hints"; tip: "Show or hide best moves (H)"; checked: app.hints; onClicked: app.setHints(!app.hints) }
                Btn { Layout.fillWidth: true; Layout.preferredWidth: 2; text: "Flip"; tip: "Flip the board (F)"; onClicked: app.flip() }
            }
        }
    }
    Binding { target: board; property: "highlighted"; value: best.hovered }
}
