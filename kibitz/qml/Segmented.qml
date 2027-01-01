import QtQuick
import QtQuick.Layouts
import "."

// A row of choices. options: [{value, label, tip}]
Rectangle {
    id: seg
    property var options: []
    property string value: ""
    signal picked(string value)
    implicitHeight: 36
    color: Theme.window
    radius: Theme.radius
    RowLayout {
        anchors { fill: parent; margins: 3 }
        spacing: 3
        Repeater {
            model: seg.options
            Btn {
                required property var modelData
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 1
                text: modelData.label
                tip: modelData.tip || ""
                checked: seg.value === modelData.value
                background: Rectangle {
                    radius: 6
                    color: parent.checked ? Theme.hover : parent.hovered ? Theme.raised : "transparent"
                }
                onClicked: seg.picked(modelData.value)
            }
        }
    }
}
