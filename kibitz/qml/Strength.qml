import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Stockfish strength. 0 means full strength, shown at the right end of the slider.
RowLayout {
    id: s
    property int elo: 1600
    signal picked(int elo)
    spacing: 12
    Text { text: "Strength"; color: Theme.muted; font { family: Theme.font; pixelSize: 13 } }
    Slider {
        id: slider
        Layout.fillWidth: true
        from: 1300; to: 3200; stepSize: 50
        focusPolicy: Qt.NoFocus
        value: s.elo === 0 ? 3200 : s.elo
        function result() { return value >= 3200 ? 0 : Math.max(1320, Math.min(3190, value)) }
        onPressedChanged: if (!pressed) s.picked(result())
        background: Rectangle {
            x: slider.leftPadding; y: slider.topPadding + slider.availableHeight / 2 - 2
            width: slider.availableWidth; height: 4; radius: 2; color: Theme.hover
            Rectangle { width: slider.visualPosition * parent.width; height: 4; radius: 2; color: Theme.accent }
        }
        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: 16; height: 16; radius: 8; color: slider.pressed ? Theme.accent : Theme.text
        }
    }
    Text {
        Layout.preferredWidth: 62
        horizontalAlignment: Text.AlignRight
        text: slider.result() === 0 ? "Full" : slider.result()
        color: Theme.text
        font { family: Theme.font; pixelSize: 13; weight: Font.DemiBold }
    }
}
