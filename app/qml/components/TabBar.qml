import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme

/*
 * Pestañas internas de un módulo (subrayado azul de 2 px).
 *   tabs: [{ text, icon?, count? }] o lista de textos
 *   currentIndex / activated(index)
 * Si no caben, se desplazan horizontalmente (nunca se recortan).
 */
Item {
    id: root
    property var tabs: []
    property int currentIndex: 0
    signal activated(int index)

    implicitHeight: 44
    implicitWidth: row.implicitWidth

    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 1
        color: T.border
    }

    Flickable {
        anchors.fill: parent
        contentWidth: row.implicitWidth
        contentHeight: height
        clip: true
        interactive: contentWidth > width
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.HorizontalFlick

        Row {
            id: row
            height: parent.height
            spacing: 4
            Repeater {
                model: root.tabs
                delegate: Item {
                    id: tab
                    readonly property var spec: typeof modelData === "string" ? { text: modelData } : modelData
                    readonly property bool active: root.currentIndex === index
                    height: row.height
                    width: content.implicitWidth + 24
                    Rectangle {
                        anchors { fill: parent; topMargin: 4; bottomMargin: 6 }
                        radius: Theme.buttonRadius
                        color: tabMouse.containsMouse && !tab.active ? T.hover : "transparent"
                        Behavior on color { ColorAnimation { duration: Theme.animFast } }
                    }
                    Row {
                        id: content
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: -1
                        spacing: 8
                        Icon {
                            visible: !!tab.spec.icon
                            anchors.verticalCenter: parent.verticalCenter
                            name: tab.spec.icon || ""
                            size: Theme.iconButton
                            color: tab.active ? T.accent : T.textSec
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: tab.spec.text || ""
                            font.pixelSize: Theme.fontBody + 0.5
                            font.weight: tab.active ? Font.DemiBold : Font.Medium
                            color: tab.active ? T.accent : (tabMouse.containsMouse ? T.text : T.textSec)
                        }
                        Rectangle {
                            visible: tab.spec.count !== undefined && Number(tab.spec.count) > 0
                            anchors.verticalCenter: parent.verticalCenter
                            height: 18
                            width: Math.max(18, countText.implicitWidth + 10)
                            radius: 9
                            color: tab.active ? T.accent : T.subtle
                            Text {
                                id: countText
                                anchors.centerIn: parent
                                text: String(tab.spec.count || "")
                                font.pixelSize: Theme.fontCaption
                                font.weight: Font.DemiBold
                                color: tab.active ? T.white : T.textSec
                            }
                        }
                    }
                    Rectangle {
                        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                        height: 2
                        radius: 1
                        color: T.accent
                        visible: tab.active
                    }
                    MouseArea {
                        id: tabMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: { root.currentIndex = index; root.activated(index) }
                    }
                    Accessible.role: Accessible.PageTab
                    Accessible.name: tab.spec.text || ""
                }
            }
        }
    }
}
