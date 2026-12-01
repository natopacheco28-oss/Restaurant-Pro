import QtQuick
import QtQuick.Controls as C
import Theme

/* Opción de menú: icono 16 px opcional, texto 13 px, hover #F1F5F9.
   danger: true → texto/icono en rojo (acciones destructivas o salir). */
C.MenuItem {
    id: item
    property string iconName: ""
    property bool danger: false
    implicitHeight: 36
    hoverEnabled: true
    leftPadding: 10
    rightPadding: 10

    contentItem: Row {
        spacing: 10
        Icon {
            visible: item.iconName.length > 0
            anchors.verticalCenter: parent.verticalCenter
            name: item.iconName
            size: Theme.iconButton
            color: !item.enabled ? T.disabledText : item.danger ? T.danger : T.textSec
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: item.text
            font.pixelSize: Theme.fontBody
            font.weight: Font.Medium
            color: !item.enabled ? T.disabledText : item.danger ? T.danger : T.text
        }
    }
    background: Rectangle {
        implicitWidth: 236
        radius: 6
        color: item.highlighted || item.hovered
               ? (item.danger ? T.dangerBg : T.hover) : "transparent"
    }
    HoverHandler { cursorShape: item.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor }
}
