import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme

/* Confirmación de acción (destructiva por defecto): icono, mensaje,
   Cancelar (secundario) y Confirmar (rojo). */
DialogWindow {
    id: dialog
    preferredWidth: 480
    property string heading: "¿Confirmas esta acción?"
    property string message: ""
    property string confirmText: "Confirmar"
    property bool destructive: true
    signal confirmed()

    ColumnLayout {
        width: parent.width
        spacing: 20

        RowLayout {
            Layout.fillWidth: true
            spacing: 16
            Rectangle {
                Layout.preferredWidth: 40
                Layout.preferredHeight: 40
                Layout.alignment: Qt.AlignTop
                radius: 20
                color: dialog.destructive ? T.dangerBg : T.infoBg
                Icon {
                    anchors.centerIn: parent
                    name: dialog.destructive ? "triangle-alert" : "circle-help"
                    size: 20
                    color: dialog.destructive ? T.danger : T.accent
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6
                Text {
                    Layout.fillWidth: true
                    text: dialog.heading
                    font.pixelSize: Theme.fontTitle
                    font.weight: Font.DemiBold
                    color: T.text
                    wrapMode: Text.WordWrap
                }
                Text {
                    Layout.fillWidth: true
                    visible: dialog.message.length > 0
                    text: dialog.message
                    font.pixelSize: Theme.fontBody
                    lineHeight: 1.25
                    color: T.textSec
                    wrapMode: Text.WordWrap
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Item { Layout.fillWidth: true }
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                variant: dialog.destructive ? "danger" : "primary"
                text: dialog.confirmText
                onClicked: { dialog.accepted(); dialog.confirmed(); dialog.close() }
            }
        }
    }
}
