import QtQuick
import QtQuick.Shapes
import "."

// Arrow between two square centres.
Item {
    id: a
    property point start
    property point end
    property real cell: 80
    property color colour: "white"
    property real thickness: 0.2
    readonly property real dx: end.x - start.x
    readonly property real dy: end.y - start.y
    readonly property real span: Math.sqrt(dx * dx + dy * dy)
    readonly property real w: cell * thickness / 2
    readonly property real head: cell * (0.24 + thickness * 0.75)
    readonly property real tail: cell * 0.3
    x: start.x; y: start.y
    rotation: Math.atan2(dy, dx) * 180 / Math.PI
    transformOrigin: Item.TopLeft
    Shape {
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: -1
            fillColor: a.colour
            startX: a.tail; startY: -a.w
            PathLine { x: a.span - a.head; y: -a.w }
            PathLine { x: a.span - a.head; y: -a.head * 0.62 }
            PathLine { x: a.span; y: 0 }
            PathLine { x: a.span - a.head; y: a.head * 0.62 }
            PathLine { x: a.span - a.head; y: a.w }
            PathLine { x: a.tail; y: a.w }
            PathLine { x: a.tail; y: -a.w }
        }
    }
}
