import QtQuick
import QtQuick.Controls as C

/* Botón cuadrado de icono (glifo) con fondo al hover y tooltip. */
Rectangle {
    id: root
    property string glyph: ""
    property string tip: ""
    property color glyphColor: T.text
    signal clicked()

    width: 34; height: 34
    radius: 6
    color: mouse.pressed ? T.border : (mouse.containsMouse ? T.rowAlt : "transparent")

    Text {
        anchors.centerIn: parent
        text: root.glyph
        font.pixelSize: 16
        color: root.glyphColor
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
    C.ToolTip.visible: root.tip.length > 0 && mouse.containsMouse
    C.ToolTip.text: root.tip
    C.ToolTip.delay: 600
}
