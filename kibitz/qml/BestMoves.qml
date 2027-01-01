import QtQuick
import QtQuick.Layouts
import "."

Item {
    id: best
    property int hovered: -1
    readonly property bool has: app.lines.length > 0
    readonly property int box: app.practice !== "" ? 188 : 117
    implicitHeight: 27 + box
    RowLayout {
        width: parent.width; height: 20
        Text { text: app.linesTitle; color: Theme.text; font { family: Theme.font; pixelSize: 13; weight: Font.DemiBold } }
        Item { Layout.fillWidth: true }
        Text { visible: best.has || app.practice !== ""; text: app.practice !== "" ? app.practiceMove : "Depth " + app.depth; color: Theme.muted; font { family: Theme.font; pixelSize: 12 } }
    }
    Repeater {
        model: 3
        Rectangle {
            id: row
            required property int index
            readonly property var line: app.lines[index]
            objectName: "best-" + index
            y: 24 + index * 40
            width: best.width; height: 37; radius: 6
            visible: best.has && !!line
            color: area.containsMouse ? Theme.hover : Theme.raised
            Rectangle { width: 4; height: parent.height - 14; y: 7; x: 7; radius: 2; color: Theme.hintsSoft[row.index] }
            RowLayout {
                anchors { fill: parent; leftMargin: 20; rightMargin: 12 }
                spacing: 10
                Text {
                    Layout.preferredWidth: 54
                    text: row.line ? row.line.san : ""
                    color: Theme.text
                    font { family: Theme.font; pixelSize: 16; weight: Font.DemiBold }
                }
                Text {
                    Layout.fillWidth: true
                    text: row.line ? row.line.pv : ""
                    color: Theme.muted; elide: Text.ElideRight
                    font { family: Theme.font; pixelSize: 12 }
                }
                Text {
                    text: row.line ? row.line.text : ""
                    color: Theme.text
                    font { family: Theme.font; pixelSize: 14; weight: Font.DemiBold; features: { "tnum": 1 } }
                }
            }
            MouseArea {
                id: area
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onContainsMouseChanged: best.hovered = containsMouse ? row.index : best.hovered === row.index ? -1 : best.hovered
                onClicked: { best.hovered = -1; app.playUci(row.line.uci) }
            }
        }
    }
    Text {
        objectName: "coach"
        visible: best.has && text !== ""
        readonly property int start: 24 + app.lines.length * 40 + 4
        x: 4; y: start; width: parent.width - 8; height: best.box + 24 - start
        text: app.coach
        color: Theme.text; wrapMode: Text.WordWrap; elide: Text.ElideRight
        font { family: Theme.font; pixelSize: 13 }
    }
    Rectangle {
        visible: !best.has
        y: 24; width: parent.width; height: best.box; radius: Theme.radius
        color: "transparent"; border.color: Theme.line
        ColumnLayout {
            anchors.centerIn: parent
            width: parent.width - 24
            spacing: 8
            Text {
                visible: app.coach !== ""
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: Theme.text
                font { family: Theme.font; pixelSize: 12 }
                text: app.coach
            }
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                visible: app.strayed !== "" && !app.reviewing
                spacing: 8
                Btn { objectName: "strayBack"; text: "Take back"; primary: true; onClicked: app.takeBack() }
                Btn { objectName: "strayOn"; text: "Play on"; onClicked: app.playOn() }
            }
            Text {
                visible: app.strayed === ""
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                color: app.resultText ? Theme.text : Theme.muted
                font { family: Theme.font; pixelSize: app.resultText ? 16 : 13; weight: app.resultText ? Font.DemiBold : Font.Normal }
                text: app.resultText ? app.resultText
                    : app.practiceDone ? app.practice + " practice finished"
                    : app.reviewing ? "Checking the game…"
                    : app.thinking ? app.engineName + " is thinking…"
                    : !app.myTurn ? (app.mode === "manual" ? "Enter your opponent's move" + (app.usualReply ? ", usually " + app.usualReply : "") : app.engineName + " is to move")
                    : !app.hints ? "Best moves are hidden" : "Looking…"
            }
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                visible: app.practiceDone && !app.resultText && app.strayed === ""
                spacing: 8
                Btn { objectName: "again"; text: "Practise again"; primary: true; onClicked: app.practiseAgain() }
                Btn { objectName: "keepPlaying"; text: "Keep playing"; onClicked: app.keepPlaying() }
            }
            Btn {
                Layout.alignment: Qt.AlignHCenter
                visible: app.canEngineMove && !app.reviewing
                text: "Let Stockfish move"
                onClicked: app.engineMove()
            }
            Btn {
                Layout.alignment: Qt.AlignHCenter
                visible: app.myTurn && !app.hints && !app.practiceDone
                text: "Show them"
                onClicked: app.setHints(true)
            }
        }
    }
}
