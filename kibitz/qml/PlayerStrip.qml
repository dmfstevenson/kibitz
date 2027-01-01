import QtQuick
import QtQuick.Layouts
import "."

RowLayout {
    id: strip
    property string colour: "white"
    readonly property bool isUser: colour === app.playerColour
    readonly property int lead: colour === "white" ? app.advantage : -app.advantage
    spacing: 8
    Rectangle {
        width: 14; height: 14; radius: 7
        color: strip.colour === "white" ? "#f2f3ee" : "#0c0d0f"
        border { width: 1.5; color: app.turn === strip.colour && app.resultText === "" ? Theme.accent : "#6b727c" }
    }
    Text {
        text: strip.isUser ? "You" : app.mode === "engine" ? app.engineName : "Opponent"
        color: Theme.text
        font { family: Theme.font; pixelSize: 14; weight: Font.DemiBold }
    }
    Text {
        text: strip.isUser || app.mode !== "engine" ? "" : app.thinking ? "thinking…" : app.elo ? app.elo : "full strength"
        visible: text !== ""
        color: Theme.muted
        font { family: Theme.font; pixelSize: 13 }
    }
    Row {
        Layout.leftMargin: 4
        spacing: -7
        Repeater {
            model: strip.colour === "white" ? app.capturedByWhite : app.capturedByBlack
            Image { required property string modelData; width: 21; height: 21; source: Theme.piece(modelData); sourceSize: Qt.size(42, 42); mipmap: true }
        }
    }
    Text {
        visible: strip.lead > 0
        text: "+" + strip.lead
        color: Theme.muted
        font { family: Theme.font; pixelSize: 13; weight: Font.DemiBold }
    }
    Item { Layout.fillWidth: true }
}
