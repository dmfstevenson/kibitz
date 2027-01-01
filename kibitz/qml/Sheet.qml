import QtQuick
import QtQuick.Controls.Basic
import "."

Popup {
    property string title: ""
    anchors.centerIn: Overlay.overlay
    modal: true
    focus: true
    padding: 24
    topPadding: 64
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    Overlay.modal: Rectangle { color: "#b0101214" }
    background: Rectangle {
        color: Theme.panel; radius: 12; border.color: Theme.line
        Text {
            x: 24; y: 22
            text: title; color: Theme.text
            font { family: Theme.font; pixelSize: 19; weight: Font.DemiBold }
        }
    }
}
