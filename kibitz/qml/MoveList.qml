import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Item {
    id: ml
    readonly property int offset: app.blackStarts ? 1 : 0
    readonly property int rows: Math.ceil((app.moves.length + offset) / 2)
    readonly property var current: app.ply > 0 ? app.moves[app.ply - 1] : undefined
    function follow() { list.positionViewAtIndex(Math.max(0, Math.floor((app.ply - 1 + offset) / 2)), ListView.Contain) }
    Connections { target: app; function onPositionChanged() { Qt.callLater(ml.follow) } }

    Text {
        visible: ml.rows === 0
        anchors.centerIn: parent
        text: "Your moves will appear here"
        color: Theme.muted; font { family: Theme.font; pixelSize: 13 }
    }
    ListView {
        id: list
        objectName: "moveView"
        anchors { fill: parent; bottomMargin: note.visible ? note.height + 6 : 0 }
        clip: true
        model: ml.rows
        onHeightChanged: Qt.callLater(ml.follow)
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {
            policy: list.contentHeight > list.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
            contentItem: Rectangle { implicitWidth: 5; radius: 3; color: Theme.hover }
        }
        delegate: RowLayout {
            id: row
            required property int index
            width: list.width - 8; height: 28
            spacing: 4
            Text {
                Layout.preferredWidth: 34
                text: app.firstMoveNumber + row.index + "."
                color: Theme.muted; horizontalAlignment: Text.AlignRight
                font { family: Theme.font; pixelSize: 13 }
            }
            Repeater {
                model: 2
                Rectangle {
                    id: cell
                    required property int index
                    readonly property int at: row.index * 2 + index - ml.offset
                    readonly property var move: at >= 0 ? app.moves[at] : undefined
                    Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                    Layout.topMargin: 1; Layout.bottomMargin: 1
                    radius: 5
                    color: move && app.ply === move.ply ? "#3b4a37" : area.containsMouse && move ? Theme.raised : "transparent"
                    Text {
                        anchors { verticalCenter: parent.verticalCenter; left: parent.left; leftMargin: 10 }
                        text: cell.move ? cell.move.san + " " + Theme.labelMark(cell.move.label)
                            : cell.at < 0 ? "…" : ""
                        color: cell.move ? Theme.labelColour(cell.move.label) : Theme.muted
                        font { family: Theme.font; pixelSize: 14; weight: Font.Medium }
                    }
                    MouseArea {
                        id: area
                        anchors.fill: parent; hoverEnabled: true; enabled: !!cell.move
                        cursorShape: Qt.PointingHandCursor
                        onClicked: app.goTo(cell.move.ply)
                    }
                }
            }
        }
    }
    Rectangle {
        id: note
        visible: !!ml.current && ml.current.label !== ""
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 32; radius: 6; color: Theme.raised
        Text {
            anchors { fill: parent; leftMargin: 12; rightMargin: 12 }
            verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight
            textFormat: Text.StyledText
            color: Theme.text
            font { family: Theme.font; pixelSize: 13 }
            text: note.visible ? "<font color='" + Theme.labelColour(ml.current.label) + "'><b>"
                + ml.current.label.charAt(0).toUpperCase() + ml.current.label.slice(1) + "</b></font>&nbsp; "
                + (ml.current.better ? "Better was <b>" + ml.current.better + "</b>" : "") : ""
        }
    }
}
