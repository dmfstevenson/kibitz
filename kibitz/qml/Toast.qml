import QtQuick
import "."

Rectangle {
    id: t
    property bool bad: false
    function show(kind, text) { label.text = text; bad = kind === "error"; opacity = 1; timer.restart() }
    width: Math.min(label.implicitWidth + 32, parent ? parent.width - 32 : 400); height: 38; radius: 8
    color: bad ? "#5a2a2c" : "#0f1113"
    border.color: bad ? "#e05d5d" : Theme.line
    opacity: 0; visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: 180 } }
    Text {
        id: label
        anchors { fill: parent; leftMargin: 16; rightMargin: 16 }
        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight
        color: Theme.text; font { family: Theme.font; pixelSize: 13 }
    }
    Timer { id: timer; interval: 3500; onTriggered: t.opacity = 0 }
}
