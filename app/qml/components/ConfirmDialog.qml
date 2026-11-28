import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "."

/* Confirmación de acción destructiva (Cancelar / Confirmar en rojo). */
C.Dialog {
    id: dialog
    width: 380
    property string message: "¿Confirmas esta acción?"
    signal confirmed()

    ColumnLayout {
        width: parent.width
        spacing: 12
        Text {
            text: dialog.message
            font.pixelSize: 13
            color: T.text
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            AppButton { variant: "ghost"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                variant: "danger"
                text: "Confirmar"
                onClicked: { dialog.accepted(); dialog.confirmed(); dialog.close() }
            }
        }
    }
}
