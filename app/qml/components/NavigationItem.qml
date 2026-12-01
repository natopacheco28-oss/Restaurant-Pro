import QtQuick
import QtQuick.Controls as C
import Theme

/*
 * Opción del menú lateral (44 px, radio 8, icono 20, texto 14 px / 500).
 * Estados: normal, hover (#F1F5F9 + icono azul) y seleccionado (#EFF6FF,
 * texto/icono azul, semibold e indicador lateral de 3 px).
 * En modo compacto solo muestra el icono (con tooltip).
 */
C.AbstractButton {
    id: control
    property string label: ""
    property string iconName: ""
    property bool selected: false
    property bool compact: false
    property int badgeCount: 0
    property string badgeKind: "accent"     // accent | danger | warning

    implicitHeight: Theme.navItemHeight
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: label
    Accessible.role: Accessible.PageTab

    readonly property color badgeColor: badgeKind === "danger" ? T.danger
                                      : badgeKind === "warning" ? T.warning : T.accent

    background: Rectangle {
        radius: Theme.buttonRadius
        color: control.selected ? T.selected
             : control.pressed ? T.pressed
             : control.hovered ? T.hover : "transparent"
        Behavior on color { ColorAnimation { duration: Theme.animFast } }

        Rectangle {    // indicador lateral
            width: 3
            radius: 1.5
            anchors { left: parent.left; verticalCenter: parent.verticalCenter }
            height: control.selected ? 22 : 0
            color: T.accent
            Behavior on height { NumberAnimation { duration: Theme.animBase; easing.type: Easing.OutCubic } }
        }
        Rectangle {    // foco de teclado
            anchors.fill: parent
            radius: Theme.buttonRadius
            color: "transparent"
            border.width: 2
            border.color: Qt.rgba(0.231, 0.51, 0.965, 0.45)
            visible: control.visualFocus
        }
    }

    contentItem: Item {
        Icon {
            id: navIcon
            x: control.compact ? (parent.width - width) / 2 : 12
            anchors.verticalCenter: parent.verticalCenter
            name: control.iconName
            size: Theme.iconNav
            color: control.selected || control.hovered ? T.accent : T.textSec
            Behavior on x { NumberAnimation { duration: Theme.animSlow; easing.type: Easing.OutCubic } }
        }
        Text {
            anchors { left: navIcon.right; leftMargin: 12; right: badge.visible ? badge.left : parent.right
                      rightMargin: 8; verticalCenter: parent.verticalCenter }
            text: control.label
            opacity: control.compact ? 0 : 1
            visible: opacity > 0
            font.pixelSize: Theme.fontNormal
            font.weight: control.selected ? Font.DemiBold : Font.Medium
            color: control.selected ? T.accent : T.navText
            elide: Text.ElideRight
            Behavior on opacity { NumberAnimation { duration: Theme.animFast } }
        }
        Rectangle {    // contador (expandido)
            id: badge
            visible: control.badgeCount > 0 && !control.compact
            anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
            height: 20
            width: Math.max(20, badgeText.implicitWidth + 12)
            radius: 10
            color: control.badgeColor
            Text {
                id: badgeText
                anchors.centerIn: parent
                text: control.badgeCount > 99 ? "99+" : control.badgeCount
                font.pixelSize: 11
                font.weight: Font.DemiBold
                color: T.white
            }
        }
        Rectangle {    // punto (compacto)
            visible: control.badgeCount > 0 && control.compact
            width: 8; height: 8; radius: 4
            color: control.badgeColor
            border.width: 2
            border.color: T.surface
            x: navIcon.x + navIcon.width - 3
            y: navIcon.y - 2
        }
    }

    HoverHandler { cursorShape: Qt.PointingHandCursor }
    C.ToolTip.visible: compact && hovered
    C.ToolTip.text: label
    C.ToolTip.delay: 250
}
