import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme

/*
 * Tarjeta de producto para el punto de venta: foto (cover), nombre,
 * categoría, precio y botón agregar de 32×32.
 */
Rectangle {
    id: root
    property string name: ""
    property string category: ""
    property string price: ""
    property string image: ""
    property bool available: true
    property string actionIcon: "plus"
    property string actionTip: "Agregar al ticket"
    property string unavailableText: "No disponible"
    signal addClicked()

    implicitWidth: 170
    implicitHeight: Theme.posCardHeight
    radius: Theme.cardRadius
    color: T.surface
    border.width: 1
    border.color: mouse.containsMouse && root.available ? T.secondary : T.border
    opacity: root.available ? 1 : 0.75
    Behavior on border.color { ColorAnimation { duration: Theme.animFast } }

    // elevación sutil al pasar el ratón
    Rectangle {
        z: -1
        anchors.fill: parent
        anchors.topMargin: mouse.containsMouse ? 4 : 1
        anchors.bottomMargin: mouse.containsMouse ? -4 : -1
        radius: root.radius
        color: mouse.containsMouse ? "#140F172A" : "#0A0F172A"
        Behavior on anchors.topMargin { NumberAnimation { duration: Theme.animFast } }
    }

    ProductThumbnail {
        id: photo
        anchors { top: parent.top; left: parent.left; right: parent.right; margins: 8 }
        height: Theme.posPhotoHeight
        radius: Theme.photoRadius
        source: root.image
        StatusBadge {
            visible: !root.available
            anchors { top: parent.top; left: parent.left; margins: 8 }
            text: root.unavailableText
            kind: "danger"
        }
    }

    ColumnLayout {
        anchors { top: photo.bottom; left: parent.left; right: parent.right; bottom: parent.bottom
                  leftMargin: 12; rightMargin: 10; topMargin: 8; bottomMargin: 10 }
        spacing: 2

        Text {
            id: nameText
            Layout.fillWidth: true
            text: root.name
            font.pixelSize: Theme.fontBody + 0.5
            font.weight: Font.DemiBold
            color: T.text
            elide: Text.ElideRight
            maximumLineCount: 2
            wrapMode: Text.Wrap
            lineHeight: 1.1
        }
        Text {
            Layout.fillWidth: true
            // con nombre a 2 líneas se omite la categoría: el precio nunca se sale
            visible: root.category.length > 0 && nameText.lineCount < 2
            text: root.category
            font.pixelSize: Theme.fontSmall - 1
            color: T.textMuted
            elide: Text.ElideRight
        }
        Item { Layout.fillHeight: true }
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            Text {
                Layout.fillWidth: true
                text: root.price
                font.pixelSize: Theme.fontLarge - 0.5
                font.weight: Font.Bold
                color: T.text
                elide: Text.ElideRight
            }
            Rectangle {
                Layout.preferredWidth: 32
                Layout.preferredHeight: 32
                radius: Theme.buttonRadius
                color: addMouse.pressed ? T.accentPressed
                     : (addMouse.containsMouse || mouse.containsMouse) ? T.accent : T.selected
                Behavior on color { ColorAnimation { duration: Theme.animFast } }
                Icon {
                    anchors.centerIn: parent
                    name: root.actionIcon
                    size: Theme.iconButton
                    color: (addMouse.containsMouse || mouse.containsMouse) ? T.white : T.accent
                }
                MouseArea {
                    id: addMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.addClicked()
                }
                C.ToolTip.visible: addMouse.containsMouse && root.actionTip.length > 0
                C.ToolTip.text: root.actionTip
                C.ToolTip.delay: 500
            }
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        z: -1
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.addClicked()
    }
    Accessible.role: Accessible.Button
    Accessible.name: root.name + " " + root.price
}
