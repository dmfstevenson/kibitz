import QtQuick
import QtQuick.Layouts
import "."

Sheet {
    id: d
    title: "New game"
    property string colour: "white"
    property string mode: "engine"
    property int elo: 1600
    onAboutToShow: { colour = app.playerColour; mode = app.mode; elo = app.elo }
    contentItem: ColumnLayout {
        spacing: 20
        ColumnLayout {
            spacing: 8
            Text { text: "I play"; color: Theme.muted; font { family: Theme.font; pixelSize: 13 } }
            RowLayout {
                spacing: 12
                Repeater {
                    model: [{ v: "white", t: "White", p: ["wK"] }, { v: "black", t: "Black", p: ["bK"] }, { v: "random", t: "Random", p: ["wK", "bK"] }]
                    Rectangle {
                        id: card
                        required property var modelData
                        readonly property bool on: d.colour === modelData.v
                        objectName: "colour-" + modelData.v
                        implicitWidth: 120; implicitHeight: 112; radius: Theme.radius
                        color: on ? "#3b4a37" : area.containsMouse ? Theme.hover : Theme.raised
                        border { width: on ? 2 : 0; color: Theme.accent }
                        Row {
                            anchors.horizontalCenter: parent.horizontalCenter
                            y: 12; spacing: -22
                            Repeater {
                                model: card.modelData.p
                                Rectangle {
                                    required property string modelData
                                    width: 60; height: 60; radius: 30
                                    color: "#8aa873"
                                    Image { anchors { fill: parent; margins: 5 } source: Theme.piece(parent.modelData); sourceSize: Qt.size(120, 120); mipmap: true }
                                }
                            }
                        }
                        Text {
                            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 11 }
                            text: card.modelData.t; color: Theme.text
                            font { family: Theme.font; pixelSize: 14; weight: Font.DemiBold }
                        }
                        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: d.colour = card.modelData.v }
                    }
                }
            }
        }
        ColumnLayout {
            spacing: 8
            Text { text: "The other side"; color: Theme.muted; font { family: Theme.font; pixelSize: 13 } }
            Segmented {
                Layout.fillWidth: true
                options: [{ value: "engine", label: "Stockfish plays" }, { value: "manual", label: "I enter the moves" }]
                value: d.mode
                onPicked: v => d.mode = v
            }
        }
        Strength {
            Layout.fillWidth: true
            opacity: d.mode === "engine" ? 1 : 0.35
            enabled: d.mode === "engine"
            elo: d.elo
            onPicked: v => d.elo = v
        }
        RowLayout {
            spacing: 8
            Item { Layout.fillWidth: true }
            Btn { text: "Cancel"; onClicked: d.close() }
            Btn { objectName: "start"; text: "Start game"; primary: true; onClicked: { app.newGame(d.colour, d.mode, d.elo); d.close() } }
        }
    }
}
