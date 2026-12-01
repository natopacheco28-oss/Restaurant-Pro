import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme

/*
 * Barra superior (64 px, blanca, borde inferior 1 px):
 * contraer menú · sección actual + ruta · buscador global (260×36) ·
 * notificaciones · avatar (32 px) con nombre y menú de cuenta.
 */
Rectangle {
    id: root
    property string sectionTitle: ""
    property string breadcrumb: ""
    property bool sidebarCompact: false
    property alias searchField: search
    property int notificationCount: 0
    property string userName: ""
    property string userRole: ""

    signal toggleSidebar()
    signal searchRequested(string text)
    signal notificationsClicked(Item anchorItem)
    signal accountClicked(Item anchorItem)

    implicitHeight: Theme.topbarHeight
    color: T.surface

    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 1
        color: T.border
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: Theme.pageMargin
        spacing: 12

        IconButton {
            iconName: root.sidebarCompact ? "panel-left-open" : "panel-left-close"
            iconSize: Theme.iconNav
            implicitWidth: 36
            implicitHeight: 36
            tip: root.sidebarCompact ? "Expandir menú" : "Contraer menú"
            onClicked: root.toggleSidebar()
        }

        Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: 28; color: T.border }

        Column {
            Layout.fillWidth: true
            Layout.leftMargin: 4
            spacing: 1
            Text {
                width: parent.width
                text: root.sectionTitle
                font.pixelSize: Theme.fontLarge
                font.weight: Font.DemiBold
                color: T.text
                elide: Text.ElideRight
            }
            Text {
                width: parent.width
                text: root.breadcrumb
                font.pixelSize: Theme.fontSmall
                color: T.textSec
                elide: Text.ElideRight
            }
        }

        SearchField {
            id: search
            compact: true
            Layout.preferredWidth: root.width < 1000 ? 200 : Theme.searchWidth
            placeholderOverride: "Buscar producto…  (F1)"
            onSearched: function (text) { root.searchRequested(text) }
        }

        IconButton {
            id: bell
            iconName: "bell"
            iconSize: Theme.iconNav
            implicitWidth: 36
            implicitHeight: 36
            tip: root.notificationCount > 0 ? root.notificationCount + " notificaciones"
                                            : "Sin notificaciones"
            onClicked: root.notificationsClicked(bell)
            Rectangle {
                visible: root.notificationCount > 0
                height: 16
                width: Math.max(16, countText.implicitWidth + 8)
                radius: 8
                anchors { top: parent.top; right: parent.right; topMargin: 2; rightMargin: 0 }
                color: T.danger
                border.width: 2
                border.color: T.surface
                Text {
                    id: countText
                    anchors.centerIn: parent
                    text: root.notificationCount > 9 ? "9+" : root.notificationCount
                    font.pixelSize: 9
                    font.weight: Font.Bold
                    color: T.white
                }
            }
        }

        Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: 28; color: T.border }

        // ---------- cuenta ----------
        C.AbstractButton {
            id: account
            implicitHeight: 40
            implicitWidth: accountRow.implicitWidth + 12
            hoverEnabled: true
            Accessible.name: "Cuenta de " + root.userName
            onClicked: root.accountClicked(account)
            background: Rectangle {
                radius: Theme.buttonRadius
                color: account.pressed ? T.pressed : account.hovered ? T.hover : "transparent"
                Behavior on color { ColorAnimation { duration: Theme.animFast } }
            }
            contentItem: Item {
                Row {
                    id: accountRow
                    anchors.verticalCenter: parent.verticalCenter
                    x: 6
                    spacing: 10
                    Rectangle {
                        width: Theme.avatarSize
                        height: Theme.avatarSize
                        radius: width / 2
                        color: T.selected
                        border.width: 1
                        border.color: "#BFDBFE"
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            anchors.centerIn: parent
                            text: (root.userName || "?").charAt(0).toUpperCase()
                            font.pixelSize: Theme.fontBody
                            font.weight: Font.DemiBold
                            color: T.accent
                        }
                    }
                    Column {
                        visible: root.width >= 1100
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            text: root.userName
                            font.pixelSize: Theme.fontBody
                            font.weight: Font.DemiBold
                            color: T.text
                        }
                        Text {
                            text: root.userRole
                            font.pixelSize: Theme.fontCaption
                            color: T.textSec
                        }
                    }
                    Icon {
                        anchors.verticalCenter: parent.verticalCenter
                        name: "chevron-down"
                        size: 14
                        color: T.textSec
                    }
                }
            }
            HoverHandler { cursorShape: Qt.PointingHandCursor }
        }
    }
}
