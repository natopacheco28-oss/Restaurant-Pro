import QtQuick
import QtQuick.Controls as C
import Theme

/*
 * Botón cuadrado de solo icono con tooltip (accesible por teclado).
 *   iconName: icono Lucide · tip: texto de ayuda / nombre accesible
 *   variant: ghost (por defecto) | outline | danger
 *   iconColor: color del icono (por defecto gris #64748B)
 */
C.AbstractButton {
    id: control
    property string iconName: ""
    property string tip: ""
    property string variant: "ghost"
    property color iconColor: variant === "danger" ? T.danger : T.textSec
    property int iconSize: Theme.iconButton

    implicitWidth: Theme.buttonSmall
    implicitHeight: Theme.buttonSmall
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: tip

    background: Rectangle {
        radius: Theme.buttonRadius
        color: !control.enabled ? "transparent"
             : control.pressed ? (control.variant === "danger" ? "#FEE2E2" : T.pressed)
             : control.hovered ? (control.variant === "danger" ? T.dangerBg : T.hover)
             : control.variant === "outline" ? T.surface : "transparent"
        border.width: control.variant === "outline" ? 1 : 0
        border.color: T.border
        Behavior on color { ColorAnimation { duration: Theme.animFast } }
        Rectangle {
            anchors.fill: parent
            anchors.margins: -2
            radius: Theme.buttonRadius + 2
            color: "transparent"
            border.width: 2
            border.color: Qt.rgba(0.231, 0.51, 0.965, 0.45)
            visible: control.visualFocus
        }
    }
    contentItem: Item {
        Icon {
            anchors.centerIn: parent
            name: control.iconName
            size: control.iconSize
            color: !control.enabled ? T.disabledText
                 : (control.hovered && control.variant === "ghost"
                    && control.iconColor === T.textSec) ? T.text
                 : control.iconColor
        }
    }
    HoverHandler { cursorShape: control.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor }
    C.ToolTip.visible: tip.length > 0 && hovered
    C.ToolTip.text: tip
    C.ToolTip.delay: 500
}
