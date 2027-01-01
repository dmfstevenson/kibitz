import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Sheet {
    id: ed
    title: "Set up a position"
    closePolicy: Popup.CloseOnEscape
    property var pieces: ({})
    property string turn: "white"
    property string castling: ""
    property string colour: "white"
    property string tool: ""        // piece to place, or "" to move pieces
    property string held: ""        // piece being dragged
    property string heldFrom: ""
    property point pointer
    property bool moved: false
    property string error: ""
    readonly property real cell: Math.floor(Math.min(52, (Overlay.overlay ? Overlay.overlay.height - 200 : 416) / 8))

    // The side you play is at the bottom, as on the main board.
    function squareName(col, row) {
        const black = colour === "black"
        return String.fromCharCode(97 + (black ? 7 - col : col)) + (black ? row + 1 : 8 - row)
    }
    function refresh() {
        const fen = app.editorFen(pieces, turn, castling)
        castling = fen.split(" ")[2].replace("-", "")   // only what the kings and rooks allow
        fenField.text = fen
        fenField.cursorPosition = 0
        error = app.fenError(fen)
    }
    function read(fen) {
        const parts = fen.trim().split(/\s+/)
        pieces = app.editorPieces(fen)
        turn = parts[1] === "b" ? "black" : "white"
        castling = parts[2] && parts[2] !== "-" ? parts[2] : ""
    }
    function put(square, code) {
        const next = Object.assign({}, pieces)
        if (code) next[square] = code; else delete next[square]
        pieces = next
        refresh()
    }
    function toggleRight(letter) {
        castling = "KQkq".split("").filter(l => (castling.indexOf(l) >= 0) !== (l === letter)).join("")
        refresh()
    }
    function letGo() { held = ""; heldFrom = ""; moved = false }
    onAboutToShow: {
        read(app.fen); colour = app.playerColour; tool = ""; error = ""; letGo()
        fenField.text = app.fen   // unchanged, so en passant and the move number survive
        fenField.cursorPosition = 0
    }

    contentItem: Item {
        id: body
        implicitWidth: ed.cell * 8 + 24 + 260
        implicitHeight: ed.cell * 8

        Grid {
            id: grid
            columns: 8
            Repeater {
                model: 64
                Rectangle {
                    required property int index
                    readonly property int col: index % 8
                    readonly property int row: Math.floor(index / 8)
                    readonly property bool dark: (col + row) % 2 === 1
                    readonly property string square: ed.squareName(col, row)
                    readonly property string code: ed.pieces[square] || ""
                    width: ed.cell; height: ed.cell
                    color: dark ? Theme.boardDark : Theme.boardLight
                    Text {
                        visible: parent.col === 0
                        x: 3; y: 2
                        text: parent.square.charAt(1)
                        color: parent.dark ? Theme.boardLight : Theme.boardDark
                        font { family: Theme.font; pixelSize: 9; weight: Font.Bold }
                    }
                    Text {
                        visible: parent.row === 7
                        anchors { right: parent.right; bottom: parent.bottom; rightMargin: 3; bottomMargin: 1 }
                        text: parent.square.charAt(0)
                        color: parent.dark ? Theme.boardLight : Theme.boardDark
                        font { family: Theme.font; pixelSize: 9; weight: Font.Bold }
                    }
                    Image {
                        anchors.fill: parent
                        visible: parent.code !== "" && ed.heldFrom !== parent.square
                        source: parent.code ? Theme.piece(parent.code) : ""
                        sourceSize: Qt.size(104, 104); mipmap: true
                    }
                }
            }
        }

        ColumnLayout {
            x: ed.cell * 8 + 24; width: 260; height: parent.height
            spacing: 12
            Grid {
                id: palette
                columns: 6; spacing: 4
                Repeater {
                    model: ["wK", "wQ", "wR", "wB", "wN", "wP", "bK", "bQ", "bR", "bB", "bN", "bP"]
                    Rectangle {
                        required property string modelData
                        objectName: "tool-" + modelData
                        width: 40; height: 40; radius: 6
                        color: ed.tool === modelData ? "#a9c894" : "#87926f"
                        border { width: ed.tool === modelData ? 2 : 0; color: Theme.text }
                        Image { anchors { fill: parent; margins: 2 } source: Theme.piece(parent.modelData); sourceSize: Qt.size(80, 80); mipmap: true }
                    }
                }
            }
            Text {
                Layout.fillWidth: true; wrapMode: Text.WordWrap
                text: "Drag a piece on, or pick one and click squares. Double-click or right-click removes."
                color: Theme.muted; font { family: Theme.font; pixelSize: 12 }
            }
            RowLayout {
                spacing: 8
                Btn { Layout.fillWidth: true; Layout.preferredWidth: 1; text: "Clear"; onClicked: { ed.pieces = {}; ed.castling = ""; ed.refresh() } }
                Btn { Layout.fillWidth: true; Layout.preferredWidth: 1; text: "Start position"
                      onClicked: { ed.read("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"); ed.refresh() } }
            }
            Segmented {
                Layout.fillWidth: true
                options: [{ value: "white", label: "White to move" }, { value: "black", label: "Black to move" }]
                value: ed.turn
                onPicked: v => { ed.turn = v; ed.refresh() }
            }
            Segmented {
                Layout.fillWidth: true
                options: [{ value: "white", label: "I play White" }, { value: "black", label: "I play Black" }]
                value: ed.colour
                onPicked: v => ed.colour = v
            }
            RowLayout {
                spacing: 4
                Text { Layout.fillWidth: true; text: "Castling"; color: Theme.muted; font { family: Theme.font; pixelSize: 12 } }
                Repeater {
                    model: [["K", "White short"], ["Q", "White long"], ["k", "Black short"], ["q", "Black long"]]
                    Btn {
                        required property var modelData
                        implicitWidth: 50; implicitHeight: 30; leftPadding: 2; rightPadding: 2
                        text: (modelData[0] === modelData[0].toUpperCase() ? "W " : "B ") + (modelData[0].toUpperCase() === "K" ? "0-0" : "0-0-0")
                        size: 10; tip: modelData[1]
                        checked: ed.castling.indexOf(modelData[0]) >= 0
                        onClicked: ed.toggleRight(modelData[0])
                    }
                }
            }
            TextField {
                id: fenField
                objectName: "fenField"
                Layout.fillWidth: true
                color: Theme.text; selectionColor: Theme.accent; selectByMouse: true
                font { family: "monospace"; pixelSize: 11 }
                background: Rectangle { color: Theme.window; radius: 6; border.color: ed.error ? "#e05d5d" : fenField.activeFocus ? Theme.accent : Theme.line }
                onTextEdited: { ed.error = app.fenError(text); if (!ed.error) ed.read(text) }
            }
            Text {
                Layout.fillWidth: true; wrapMode: Text.WordWrap
                text: ed.error; visible: ed.error !== ""
                color: "#f08a8a"; font { family: Theme.font; pixelSize: 12 }
            }
            Item { Layout.fillHeight: true }
            RowLayout {
                spacing: 8
                Btn { Layout.fillWidth: true; Layout.preferredWidth: 1; text: "Cancel"; onClicked: ed.close() }
                Btn { Layout.fillWidth: true; Layout.preferredWidth: 1; objectName: "usePosition"; text: "Use position"; primary: true; enabled: ed.error === ""
                      onClicked: if (app.loadFen(fenField.text, ed.colour)) ed.close() }
            }
        }

        // One area covers the board and the palette, so pieces can be dragged between them.
        MouseArea {
            width: parent.width; height: ed.cell * 8
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            propagateComposedEvents: true
            function square(x, y) {
                const c = Math.floor(x / ed.cell), r = Math.floor(y / ed.cell)
                return c >= 0 && c < 8 && r >= 0 && r < 8 ? ed.squareName(c, r) : ""
            }
            function paletteCode(x, y) {
                const p = mapToItem(palette, x, y), item = palette.childAt(p.x, p.y)
                return item && item.modelData ? item.modelData : ""
            }
            onPressed: e => {
                const s = square(e.x, e.y), code = s ? "" : paletteCode(e.x, e.y)
                if (!s && !code) { e.accepted = false; return }
                ed.pointer = Qt.point(e.x, e.y); ed.moved = false
                if (e.button === Qt.RightButton) { if (s) ed.put(s, ""); else ed.tool = ""; return }
                if (code) { ed.tool = ed.tool === code ? "" : code; ed.held = code }
                else if (ed.tool) ed.put(s, ed.pieces[s] === ed.tool ? "" : ed.tool)
                else if (ed.pieces[s]) { ed.held = ed.pieces[s]; ed.heldFrom = s }
            }
            onPositionChanged: e => {
                if (ed.held && (ed.moved || Math.hypot(e.x - ed.pointer.x, e.y - ed.pointer.y) > 4)) { ed.moved = true; ed.pointer = Qt.point(e.x, e.y) }
            }
            onReleased: e => {
                const s = square(e.x, e.y), code = ed.held, from = ed.heldFrom
                const wasMoved = ed.moved
                ed.letGo()
                if (!code || !wasMoved) return
                if (!from) ed.tool = ""
                if (from && s !== from) ed.put(from, "")
                if (s) ed.put(s, code)
            }
            onDoubleClicked: e => {
                const s = square(e.x, e.y)
                if (!s) { e.accepted = false; return }
                ed.letGo()
                ed.put(s, "")
            }
            onCanceled: ed.letGo()
        }
        Image {
            visible: ed.held !== "" && (ed.moved || ed.heldFrom !== "")
            width: ed.cell * 1.1; height: width; z: 5
            x: ed.pointer.x - width / 2; y: ed.pointer.y - height / 2
            source: ed.held ? Theme.piece(ed.held) : ""
            sourceSize: Qt.size(120, 120); mipmap: true
        }
    }
}
