import QtQuick
import QtQuick.Layouts
import Theme

/*
 * Estado vacío: icono en círculo, título y descripción (+ acción opcional).
 * El contenido SIEMPRE queda centrado (horizontal y vertical) en el área
 * que se le asigne: con anchors.fill, Layout.fill* o tamaño implícito.
 */
Item {
    id: root
    property string iconName: "inbox"
    property string title: "Sin datos"
    property string detail: ""
    property string actionText: ""
    signal actionClicked()

    implicitWidth: 340
    implicitHeight: col.implicitHeight + 32

    ColumnLayout {
        id: col
        anchors.centerIn: parent
        width: Math.min(340, Math.max(0, root.width - 24))
        spacing: 8

        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 56
            Layout.preferredHeight: 56
            radius: 28
            color: T.hover
            Icon {
                anchors.centerIn: parent
                name: root.iconName
                size: 24
                color: T.textMuted
            }
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 4
            Layout.maximumWidth: col.width
            text: root.title
            font.pixelSize: Theme.fontSubtitle
            font.weight: Font.DemiBold
            color: T.text
            elide: Text.ElideRight
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            Layout.fillWidth: true
            visible: root.detail.length > 0
            text: root.detail
            font.pixelSize: Theme.fontBody
            color: T.textSec
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
        }
        AppButton {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 6
            visible: root.actionText.length > 0
            variant: "outline"
            text: root.actionText
            onClicked: root.actionClicked()
        }
    }
}
