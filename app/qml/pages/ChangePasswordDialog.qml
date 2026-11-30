import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Cambio de clave maestra (requiere modo edición). */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    ColumnLayout {
        width: parent.width
        spacing: 10

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Clave actual"; font.pixelSize: 12; color: T.textSec }
            Field { id: curInput; Layout.fillWidth: true; echoMode: TextInput.Password }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Nueva clave"; font.pixelSize: 12; color: T.textSec }
            Field { id: newInput; Layout.fillWidth: true; echoMode: TextInput.Password }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Confirmar nueva clave"; font.pixelSize: 12; color: T.textSec }
            Field { id: confirmInput; Layout.fillWidth: true; echoMode: TextInput.Password }
        }
        Text {
            id: errorLabel
            Layout.fillWidth: true
            visible: text.length > 0
            font.pixelSize: 12
            color: T.danger
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dialog.close() }
            AppButton {
                text: "Cambiar clave"
                onClicked: {
                    var r = Security.change_password(curInput.text, newInput.text,
                                                     confirmInput.text)
                    if (r.ok) {
                        Bridge.notify("Seguridad", r.message || "Clave actualizada.",
                                      "success")
                        dialog.close()
                    } else {
                        errorLabel.text = r.message || "No se pudo cambiar la clave."
                    }
                }
            }
        }
    }
}
