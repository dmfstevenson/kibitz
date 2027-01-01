import QtQuick
import QtQuick.Shapes
import "."

Item {
    id: board
    property bool flipped: app.flipped
    property int highlighted: -1          // best move row under the pointer
    readonly property real cell: width / 8
    property string selected: ""
    property var targets: []
    property string dragging: ""
    property real dragX: 0
    property real dragY: 0
    readonly property alias promotion: picker

    function squareX(s) { const f = s.charCodeAt(0) - 97; return (flipped ? 7 - f : f) * cell }
    function squareY(s) { const r = s.charCodeAt(1) - 49; return (flipped ? r : 7 - r) * cell }
    function centre(s) { return Qt.point(squareX(s) + cell / 2, squareY(s) + cell / 2) }
    function squareAt(x, y) {
        const c = Math.floor(x / cell), r = Math.floor(y / cell)
        if (c < 0 || c > 7 || r < 0 || r > 7) return ""
        return String.fromCharCode(97 + (flipped ? 7 - c : c)) + (flipped ? r + 1 : 8 - r)
    }
    function isTarget(s) { return targets.some(t => t.square === s) }
    function clear() { selected = ""; targets = []; dragging = "" }
    function tryMove(from, to) {
        clear()
        if (app.needsPromotion(from, to)) picker.show(from, to)
        else app.play(from, to, "")
    }
    Connections {
        target: app
        function onPositionChanged() { board.clear(); picker.visible = false }
    }

    Repeater {
        model: 64
        Rectangle {
            required property int index
            readonly property int col: index % 8
            readonly property int row: Math.floor(index / 8)
            readonly property bool dark: (col + row) % 2 === 1
            readonly property string name: board.squareAt((col + 0.5) * board.cell, (row + 0.5) * board.cell)
            x: Math.round(col * board.cell); y: Math.round(row * board.cell)
            width: Math.round((col + 1) * board.cell) - x; height: Math.round((row + 1) * board.cell) - y
            color: dark ? Theme.boardDark : Theme.boardLight
            Rectangle {
                anchors.fill: parent
                visible: parent.name === app.lastFrom || parent.name === app.lastTo || parent.name === board.selected
                color: parent.name === board.selected ? "#a05a9a3a" : "#80f6de5a"
            }
            Text {
                visible: parent.col === 0
                anchors { left: parent.left; top: parent.top; margins: board.cell * 0.05 }
                text: parent.name.charAt(1)
                color: parent.dark ? Theme.boardLight : Theme.boardDark
                font { family: Theme.font; pixelSize: Math.max(9, board.cell * 0.15); weight: Font.Bold }
            }
            Text {
                visible: parent.row === 7
                anchors { right: parent.right; bottom: parent.bottom; rightMargin: board.cell * 0.06; bottomMargin: board.cell * 0.03 }
                text: parent.name.charAt(0)
                color: parent.dark ? Theme.boardLight : Theme.boardDark
                font { family: Theme.font; pixelSize: Math.max(9, board.cell * 0.15); weight: Font.Bold }
            }
        }
    }

    // Check glow
    Shape {
        visible: app.checkSquare !== ""
        x: visible ? board.squareX(app.checkSquare) : 0
        y: visible ? board.squareY(app.checkSquare) : 0
        width: board.cell; height: board.cell
        ShapePath {
            strokeWidth: -1
            fillGradient: RadialGradient {
                centerX: board.cell / 2; centerY: board.cell / 2; centerRadius: board.cell / 2
                focalX: centerX; focalY: centerY
                GradientStop { position: 0; color: "#f0ff2020" }
                GradientStop { position: 0.45; color: "#c0e02020" }
                GradientStop { position: 1; color: "#00c01010" }
            }
            PathRectangle { width: board.cell; height: board.cell }
        }
    }

    Repeater {
        model: app.pieceModel
        Image {
            required property int pieceId
            required property string code
            required property string square
            readonly property bool held: board.dragging === square
            objectName: "piece-" + square
            width: board.cell; height: board.cell
            x: held ? board.dragX - width / 2 : board.squareX(square)
            y: held ? board.dragY - height / 2 : board.squareY(square)
            z: held ? 3 : xMove.running || yMove.running ? 2 : 1
            scale: held ? 1.12 : 1
            source: Theme.piece(code)
            sourceSize: Qt.size(Math.ceil(board.cell * 1.5), Math.ceil(board.cell * 1.5))
            smooth: true; mipmap: true
            Behavior on x { enabled: !held && !sizing.running; NumberAnimation { id: xMove; duration: 160; easing.type: Easing.OutCubic } }
            Behavior on y { enabled: !held && !sizing.running; NumberAnimation { id: yMove; duration: 160; easing.type: Easing.OutCubic } }
            Behavior on scale { NumberAnimation { duration: 80 } }
        }
    }
    // Pieces follow the board at once while the window is being resized.
    Timer { id: sizing; interval: 120 }
    onWidthChanged: sizing.restart()

    Repeater {
        model: board.targets
        Item {
            required property var modelData
            x: board.squareX(modelData.square); y: board.squareY(modelData.square)
            width: board.cell; height: board.cell; z: 4
            Rectangle {
                anchors.centerIn: parent
                width: parent.width * (modelData.capture ? 0.92 : 0.3); height: width; radius: width / 2
                color: modelData.capture ? "transparent" : "#48101810"
                border { width: modelData.capture ? board.cell * 0.08 : 0; color: "#48101810" }
            }
        }
    }

    // Best moves, weakest first so the best one is on top
    Repeater {
        model: 3
        Arrow {
            required property int index
            readonly property int rank: 2 - index
            readonly property var line: app.lines[rank]
            z: 5
            visible: !!line && board.dragging === ""
            cell: board.cell
            start: line ? board.centre(line.from) : Qt.point(0, 0)
            end: line ? board.centre(line.to) : Qt.point(0, 0)
            colour: Theme.hints[rank]
            thickness: [0.21, 0.16, 0.12][rank] + (board.highlighted === rank ? 0.05 : 0)
            opacity: board.highlighted < 0 ? [0.85, 0.72, 0.62][rank] : board.highlighted === rank ? 0.95 : 0.18
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        z: 6
        property point pressedAt
        property bool wasSelected: false
        cursorShape: board.dragging !== "" ? Qt.ClosedHandCursor : app.userCanMove ? Qt.PointingHandCursor : Qt.ArrowCursor
        onPressed: e => {
            const s = board.squareAt(e.x, e.y)
            if (board.selected !== "" && board.isTarget(s)) { board.tryMove(board.selected, s); return }
            wasSelected = s === board.selected
            const found = s ? app.legalTargets(s) : []
            if (!found.length) { board.clear(); return }
            board.selected = s
            board.targets = found
            pressedAt = Qt.point(e.x, e.y)
        }
        onPositionChanged: e => {
            if (!board.selected || !pressed) return
            if (!board.dragging && Math.hypot(e.x - pressedAt.x, e.y - pressedAt.y) < 5) return
            board.dragX = e.x; board.dragY = e.y
            board.dragging = board.selected
        }
        onReleased: e => {
            const s = board.squareAt(e.x, e.y)
            if (board.dragging) {
                if (board.isTarget(s)) board.tryMove(board.selected, s)
                else if (s === board.selected) board.dragging = ""   // a small wobble, keep it selected
                else board.clear()
            } else if (wasSelected && s === board.selected) board.clear()
        }
        onCanceled: board.clear()
    }

    PromotionPicker { id: picker; anchors.fill: parent; z: 7; board: board }
}
