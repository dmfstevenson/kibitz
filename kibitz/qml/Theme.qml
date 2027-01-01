pragma Singleton
import QtQuick

QtObject {
    readonly property color window: "#17191c"
    readonly property color panel: "#1f2226"
    readonly property color raised: "#2a2e33"
    readonly property color hover: "#343941"
    readonly property color line: "#343941"
    readonly property color text: "#e8eaed"
    readonly property color muted: "#9aa1ab"
    readonly property color accent: "#7fb069"
    readonly property color boardLight: "#e9edcc"
    readonly property color boardDark: "#6f9654"
    readonly property var hints: ["#3f8f2f", "#2f7fc4", "#d98324"]
    readonly property var hintsSoft: ["#7fb069", "#5aa9e6", "#e6a95a"]
    readonly property int radius: 8
    readonly property string font: Qt.fontFamilies().indexOf("Inter") >= 0 ? "Inter"
        : Qt.fontFamilies().indexOf("Noto Sans") >= 0 ? "Noto Sans" : Qt.application.font.family

    function labelColour(label) {
        return label === "blunder" ? "#e05d5d" : label === "mistake" ? "#e6955a" : label === "inaccuracy" ? "#e6c95a" : text
    }
    function labelMark(label) {
        return label === "blunder" ? "??" : label === "mistake" ? "?" : label === "inaccuracy" ? "?!" : ""
    }
    function piece(code) { return Qt.resolvedUrl("../assets/pieces/" + code + ".svg") }
}
