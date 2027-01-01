import QtQuick
import "."

Item {
    id: p
    property var board
    property string from: ""
    property string to: ""
    visible: false
    function show(f, t) { from = f; to = t; visible = true }
    Rectangle { anchors.fill: parent; color: "#99101214" }
    MouseArea { anchors.fill: parent; onClicked: p.visible = false }
    Rectangle {
        readonly property bool atTop: p.to !== "" && p.board.squareY(p.to) < p.height / 2
        x: p.to ? p.board.squareX(p.to) : 0
        y: atTop ? 0 : p.height - height
        width: p.board.cell; height: p.board.cell * 4
        color: "#f4f5ef"; radius: 6
        Repeater {
            model: ["q", "n", "r", "b"]
            Rectangle {
                required property string modelData
                required property int index
                width: p.board.cell; height: p.board.cell; radius: 6
                y: (parent.atTop ? index : 3 - index) * height
                color: area.containsMouse ? "#cfe0bf" : "transparent"
                Image {
                    anchors { fill: parent; margins: 4 }
                    source: Theme.piece((p.to.charAt(1) === "8" ? "w" : "b") + parent.modelData.toUpperCase())
                    sourceSize: Qt.size(160, 160)
                    mipmap: true
                }
                MouseArea {
                    id: area
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: { p.visible = false; app.play(p.from, p.to, parent.modelData) }
                }
            }
        }
    }
}
