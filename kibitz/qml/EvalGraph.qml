import QtQuick
import "."

// Who was winning after each move. White's advantage is up.
Rectangle {
    id: g
    property var points: app.graph
    property int ply: app.ply
    readonly property int last: Math.max(1, points.length - 1)
    color: Theme.window
    radius: Theme.radius
    clip: true
    onPointsChanged: canvas.requestPaint()
    onWidthChanged: canvas.requestPaint()
    onHeightChanged: canvas.requestPaint()
    function px(i) { return 8 + i / last * (width - 16) }
    function py(c) { return height / 2 - c * (height / 2 - 7) }
    Canvas {
        id: canvas
        anchors.fill: parent
        onPaint: {
            const c = getContext("2d")
            c.reset()
            const known = g.points.filter(p => p.known)
            if (known.length > 1) {
                c.beginPath()
                c.moveTo(g.px(known[0].ply), g.height)
                known.forEach(p => c.lineTo(g.px(p.ply), g.py(p.chance)))
                c.lineTo(g.px(known[known.length - 1].ply), g.height)
                c.closePath()
                c.fillStyle = "#4a4f56"; c.fill()
                c.beginPath()
                known.forEach((p, i) => i ? c.lineTo(g.px(p.ply), g.py(p.chance)) : c.moveTo(g.px(p.ply), g.py(p.chance)))
                c.strokeStyle = "#dfe2dc"; c.lineWidth = 1.75; c.lineJoin = "round"; c.stroke()
            }
            c.strokeStyle = "#59606a"; c.lineWidth = 1
            c.beginPath(); c.moveTo(0, Math.round(g.height / 2) + 0.5); c.lineTo(g.width, Math.round(g.height / 2) + 0.5); c.stroke()
            known.filter(p => p.label).forEach(p => {
                c.beginPath(); c.arc(g.px(p.ply), g.py(p.chance), 4, 0, Math.PI * 2)
                c.fillStyle = String(Theme.labelColour(p.label)); c.fill()
            })
        }
    }
    Rectangle { x: g.px(g.ply) - 1; width: 2; height: parent.height; color: Theme.accent; visible: g.points.length > 1 }
    Text {
        visible: g.points.length < 2
        anchors { left: parent.left; top: parent.top; margins: 8 }
        text: "Evaluation graph"; color: Theme.muted; font { family: Theme.font; pixelSize: 12 }
    }
    MouseArea {
        anchors.fill: parent
        enabled: g.points.length > 1
        cursorShape: Qt.PointingHandCursor
        function jump(x) { app.goTo(Math.round((x - 8) / (g.width - 16) * g.last)) }
        onPressed: e => jump(e.x)
        onPositionChanged: e => jump(e.x)
    }
}
