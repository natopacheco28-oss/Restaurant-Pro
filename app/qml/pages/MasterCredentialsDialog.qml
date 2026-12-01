import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Ctrl+M — ventana OCULTA para el desarrollador (usuario maestro).
   Fija el usuario/clave que usará el NEGOCIO en ESTA PC (licencia
   vinculada al hardware). Sin sesión maestra no se abre. */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    onAboutToShow: {
        okLabel.text = ""
        errorLabel.text = ""
        newUser.text = License.sessionUser
        newPass.text = ""
        confirmPass.text = ""
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        Text {
            text: "Credenciales del negocio (desarrollador)"
            font.pixelSize: 15
            font.weight: Font.DemiBold
            color: T.text
        }
        Text {
            Layout.fillWidth: true
            text: "Define el usuario y clave con los que el cliente abrirá " +
                  "el software en ESTA PC. Vinculados al HWID " +
                  (License.license_info().hwid || "") + ". Si el programa se " +
                  "copia a otra PC, estas credenciales se descartan y " +
                  "regresan las tuyas (nato)."
            font.pixelSize: 12
            color: T.textSec
            wrapMode: Text.WordWrap
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Usuario del negocio"; font.pixelSize: 12; color: T.textSec }
            Field { id: newUser; objectName: "mcUser"; Layout.fillWidth: true }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                spacing: 4
                Text { text: "Clave"; font.pixelSize: 12; color: T.textSec }
                Field { id: newPass; objectName: "mcPass"; Layout.fillWidth: true; echoMode: TextInput.Password }
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                spacing: 4
                Text { text: "Confirmar clave"; font.pixelSize: 12; color: T.textSec }
                Field { id: confirmPass; objectName: "mcConfirm"; Layout.fillWidth: true; echoMode: TextInput.Password }
            }
        }

        Text {
            id: okLabel
            objectName: "mcOk"
            Layout.fillWidth: true
            visible: text.length > 0
            font.pixelSize: 12; color: T.success
            wrapMode: Text.WordWrap
        }
        Text {
            id: errorLabel
            objectName: "mcError"
            Layout.fillWidth: true
            visible: text.length > 0
            font.pixelSize: 12; color: T.danger
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "secondary"; text: "Cerrar"; onClicked: dialog.close() }
            AppButton {
                text: "Guardar credenciales"
                onClicked: {
                    var r = License.set_business_credentials(
                        newUser.text.trim(), newPass.text, confirmPass.text)
                    if (r.ok) {
                        okLabel.text = r.message || "Guardado."
                        errorLabel.text = ""
                    } else {
                        errorLabel.text = r.message || "No se pudo guardar."
                    }
                }
            }
        }
    }
}
