import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "navigation.js" as Nav

/*
 * Menú lateral principal: 248 px expandido / 76 px compacto (solo iconos).
 * Logotipo 36 px + nombre 17 px semibold, grupos con títulos de 11 px,
 * desplazamiento vertical si la pantalla es baja y estado de la caja
 * maestra (servidor de la APK) al pie.
 */
Rectangle {
    id: root
    property bool compact: false
    property string currentKey: "inicio"
    property var badges: ({})            // { key: {count, kind} }
    signal navigate(string key)

    implicitWidth: compact ? Theme.sidebarCompactWidth : Theme.sidebarWidth
    color: T.surface
    clip: true

    Rectangle {    // borde derecho
        anchors { right: parent.right; top: parent.top; bottom: parent.bottom }
        width: 1
        color: T.border
        z: 2
    }

    // ---------- encabezado (logo + nombre) ----------
    Item {
        id: brand
        anchors { top: parent.top; left: parent.left; right: parent.right }
        height: Theme.topbarHeight

        Rectangle {
            id: logoBox
            width: Theme.logoSize
            height: Theme.logoSize
            radius: 10
            x: root.compact ? (root.width - width) / 2 : 16
            anchors.verticalCenter: parent.verticalCenter
            color: logoImg.visible ? "transparent" : T.accent
            Behavior on x { NumberAnimation { duration: Theme.animSlow; easing.type: Easing.OutCubic } }
            Image {
                id: logoImg
                anchors.fill: parent
                source: Bridge.logoUrl
                sourceSize.width: Theme.logoSize * 2
                sourceSize.height: Theme.logoSize * 2
                fillMode: Image.PreserveAspectFit
                mipmap: true
                smooth: true
                visible: Bridge.logoUrl.length > 0 && status === Image.Ready
            }
            Icon {
                anchors.centerIn: parent
                visible: !logoImg.visible
                name: "chef-hat"
                size: 20
                color: T.white
            }
        }
        Column {
            anchors { left: logoBox.right; leftMargin: 12; right: parent.right; rightMargin: 12
                      verticalCenter: parent.verticalCenter }
            opacity: root.compact ? 0 : 1
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Theme.animFast } }
            spacing: 0
            Text {
                width: parent.width
                text: "Restaurant Pro"
                font.pixelSize: Theme.fontBrand
                font.weight: Font.DemiBold
                color: T.text
                elide: Text.ElideRight
            }
            Text {
                width: parent.width
                visible: Bridge.businessName.length > 0
                text: Bridge.businessName
                font.pixelSize: Theme.fontSmall - 1
                color: T.textSec
                elide: Text.ElideRight
            }
        }
    }

    // ---------- grupos y módulos ----------
    Flickable {
        id: flick
        anchors { top: brand.bottom; left: parent.left; right: parent.right; bottom: footer.top }
        anchors.topMargin: 2
        contentHeight: navColumn.implicitHeight + 16
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded; width: 6 }

        Column {
            id: navColumn
            x: Theme.sidebarPadding
            width: flick.width - 2 * Theme.sidebarPadding
            spacing: 0
            Repeater {
                model: Nav.groups
                delegate: Column {
                    width: navColumn.width
                    spacing: Theme.navItemGap
                    readonly property var group: modelData
                    Item {    // título del grupo
                        width: parent.width
                        height: index === 0 ? 26 : 26 + Theme.navGroupGap - 6
                        Text {
                            anchors { left: parent.left; leftMargin: 12; bottom: parent.bottom; bottomMargin: 6 }
                            text: group.title
                            font.pixelSize: Theme.fontCaption
                            font.weight: Font.DemiBold
                            font.letterSpacing: 0.6
                            color: T.textMuted
                            opacity: root.compact ? 0 : 1
                            Behavior on opacity { NumberAnimation { duration: Theme.animFast } }
                        }
                        Rectangle {    // separador en modo compacto
                            visible: root.compact && index > 0
                            anchors { left: parent.left; right: parent.right; bottom: parent.bottom
                                      bottomMargin: 10; leftMargin: 14; rightMargin: 14 }
                            height: 1
                            color: T.border
                        }
                    }
                    Repeater {
                        model: group.items
                        delegate: NavigationItem {
                            width: navColumn.width
                            label: modelData.label
                            iconName: modelData.icon
                            compact: root.compact
                            selected: root.currentKey === modelData.key
                            badgeCount: root.badges[modelData.key] ? root.badges[modelData.key].count : 0
                            badgeKind: root.badges[modelData.key] ? root.badges[modelData.key].kind : "accent"
                            onClicked: root.navigate(modelData.key)
                        }
                    }
                }
            }
        }
    }

    // ---------- pie: caja maestra (servidor de la APK) ----------
    Item {
        id: footer
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 64
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top }
            height: 1
            color: T.border
        }
        Rectangle {
            id: chip
            anchors { fill: parent; margins: Theme.sidebarPadding; topMargin: 12; bottomMargin: 12 }
            radius: Theme.buttonRadius
            color: T.subtle
            border.width: 1
            border.color: T.border
            readonly property bool running: Comandas.networkCfg && Comandas.networkCfg.running === true
            Item {
                id: chipIcon
                width: 20; height: 20
                x: root.compact ? (chip.width - width) / 2 : 10
                anchors.verticalCenter: parent.verticalCenter
                Icon { anchors.centerIn: parent; name: "store"; size: 18; color: T.navText }
                Rectangle {
                    width: 8; height: 8; radius: 4
                    anchors { right: parent.right; bottom: parent.bottom; rightMargin: -2; bottomMargin: -1 }
                    color: chip.running ? T.success : T.textMuted
                    border.width: 2
                    border.color: T.subtle
                }
            }
            Column {
                anchors { left: chipIcon.right; leftMargin: 10; right: parent.right; rightMargin: 8
                          verticalCenter: parent.verticalCenter }
                visible: !root.compact
                Text {
                    width: parent.width
                    text: "Caja maestra"
                    font.pixelSize: Theme.fontSmall
                    font.weight: Font.DemiBold
                    color: T.text
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: chip.running
                          ? (Comandas.devices.count > 0
                             ? Comandas.devices.count + " APK conectada" + (Comandas.devices.count === 1 ? "" : "s")
                             : "Servidor de comandas activo")
                          : "Servidor detenido"
                    font.pixelSize: Theme.fontCaption
                    color: T.textSec
                    elide: Text.ElideRight
                }
            }
            MouseArea {
                id: chipMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.navigate("configuracion")
            }
            C.ToolTip.visible: chipMouse.containsMouse
            C.ToolTip.text: "Esta PC es la caja maestra de la APK (Configuración → Red)"
            C.ToolTip.delay: 500
        }
    }
}
