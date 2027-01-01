import QtQuick
import QtQuick.Controls.Basic
import "."

// Text button. `primary` fills it, `checked` marks an active choice.
AbstractButton {
    id: b
    property string tip: ""
    property bool primary: false
    property int size: 13
    implicitHeight: 34
    implicitWidth: label.implicitWidth + 24
    focusPolicy: Qt.NoFocus
    hoverEnabled: true
    opacity: enabled ? 1 : 0.38
    background: Rectangle {
        radius: 6
        color: b.primary ? (b.down ? "#6a9a56" : b.hovered ? "#8dbd77" : Theme.accent)
             : b.checked ? "#3b4a37" : b.down ? Theme.line : b.hovered ? Theme.hover : Theme.raised
        border.width: b.checked && !b.primary ? 1 : 0
        border.color: Theme.accent
        Behavior on color { ColorAnimation { duration: 90 } }
    }
    contentItem: Text {
        id: label
        text: b.text
        color: b.primary ? "#14210e" : Theme.text
        font { family: Theme.font; pixelSize: b.size; weight: b.primary ? Font.DemiBold : Font.Medium }
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    ToolTip {
        visible: b.hovered && b.tip !== ""
        delay: 600
        text: b.tip
        font { family: Theme.font; pixelSize: 12 }
        contentItem: Text { text: b.tip; color: Theme.text; font { family: Theme.font; pixelSize: 12 } }
        background: Rectangle { color: "#0f1113"; radius: 6; border.color: Theme.line }
    }
}
