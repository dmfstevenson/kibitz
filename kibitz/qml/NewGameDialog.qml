import QtQuick
import QtQuick.Layouts
import "."

Sheet {
    id: d
    title: "New game"
    property string colour: "white"
    property string mode: "engine"
    property int elo: 1600
    property bool practice: false
    property string opening: ""
    property int length: 10
    readonly property var openings: app.openings(colour)
    readonly property var levels: [1320, 1600, 2000, 0]
    onOpeningsChanged: if (openings.indexOf(opening) < 0) opening = openings[0]
    onAboutToShow: { colour = app.playerColour; mode = app.mode; elo = app.elo; practice = app.practice !== "" }
    // The practice level nearest to the strength in use
    function level() {
        if (elo === 0) return 0
        return [1320, 1600, 2000].reduce((a, b) => Math.abs(b - elo) < Math.abs(a - elo) ? b : a)
    }
    contentItem: ColumnLayout {
        spacing: d.practice ? 14 : 20
        Segmented {
            Layout.fillWidth: true
            options: [{ value: "game", label: "Full game" }, { value: "practice", label: "Practise an opening" }]
            value: d.practice ? "practice" : "game"
            onPicked: v => d.practice = v === "practice"
        }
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
            visible: d.practice
            spacing: 8
            Text { text: "Opening"; color: Theme.muted; font { family: Theme.font; pixelSize: 13 } }
            GridLayout {
                columns: 2; columnSpacing: 6; rowSpacing: 6
                Repeater {
                    model: d.openings
                    Btn {
                        required property string modelData
                        objectName: "opening-" + modelData
                        Layout.fillWidth: true; Layout.preferredWidth: 1
                        text: modelData
                        checked: d.opening === modelData
                        onClicked: d.opening = modelData
                    }
                }
            }
            Segmented {
                Layout.fillWidth: true
                options: [{ value: "10", label: "First 10 moves" }, { value: "15", label: "First 15 moves" }]
                value: d.length
                onPicked: v => d.length = Number(v)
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
        Segmented {
            Layout.fillWidth: true
            visible: d.practice
            opacity: d.mode === "engine" ? 1 : 0.35
            enabled: d.mode === "engine"
            options: d.levels.map(v => ({ value: String(v), label: v ? String(v) : "Full" }))
            value: d.level()
            onPicked: v => d.elo = Number(v)
        }
        Strength {
            Layout.fillWidth: true
            visible: !d.practice
            opacity: d.mode === "engine" ? 1 : 0.35
            enabled: d.mode === "engine"
            elo: d.elo
            onPicked: v => d.elo = v
        }
        RowLayout {
            spacing: 8
            Item { Layout.fillWidth: true }
            Btn { text: "Cancel"; onClicked: d.close() }
            Btn {
                objectName: "start"; text: d.practice ? "Start practice" : "Start game"; primary: true
                onClicked: {
                    if (d.practice) app.practise(d.opening, d.colour, d.mode, d.level(), d.length)
                    else app.newGame(d.colour, d.mode, d.elo)
                    d.close()
                }
            }
        }
    }
}
