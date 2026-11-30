import QtQuick
import QtQuick.Controls as C
import Theme

/* Menú desplegable con el estilo del sistema (radio 10, sombra suave). */
C.Menu {
    id: menu
    implicitWidth: 248
    padding: 6
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.animFast }
        NumberAnimation { property: "scale"; from: 0.97; to: 1; duration: Theme.animFast
                          easing.type: Easing.OutCubic }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 90 } }
    background: Rectangle {
        implicitWidth: 248
        color: T.surface
        radius: 10
        border.width: 1
        border.color: T.border
        Rectangle {
            z: -1
            anchors.fill: parent
            anchors.topMargin: 6
            anchors.bottomMargin: -8
            anchors.leftMargin: -2
            anchors.rightMargin: -2
            radius: 12
            color: "#1A0F172A"
        }
    }
    delegate: AppMenuItem { }
}
