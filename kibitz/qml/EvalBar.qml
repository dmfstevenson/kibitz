import QtQuick
import "."

Rectangle {
    id: bar
    readonly property bool whiteAhead: app.evalChance >= 0
    readonly property bool whiteLow: !app.flipped
    color: "#3a3e44"
    radius: 4
    clip: true
    Rectangle {
        width: parent.width
        height: parent.height * (0.5 + app.evalChance * 0.48)
        y: bar.whiteLow ? parent.height - height : 0
        radius: 4
        color: "#eceee8"
        Behavior on height { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
    }
    Rectangle { width: parent.width; height: 1; y: parent.height / 2; color: "#80e05d5d" }
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        y: bar.whiteAhead === bar.whiteLow ? parent.height - height - 5 : 5
        text: /^[+-]?\d+\.\d+$/.test(app.evalText) ? Math.abs(parseFloat(app.evalText)).toFixed(1) : app.evalText.replace(/^-/, "")
        color: bar.whiteAhead ? "#24272b" : "#eceee8"
        font { family: Theme.font; pixelSize: 11; weight: Font.Bold }
    }
}
