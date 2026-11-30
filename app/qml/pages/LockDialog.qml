import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Desbloqueo (o configuración inicial) de la clave maestra. */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    property bool configuring: false
    property real waitSeconds: 0

    Component.onCompleted: configuring = !Security.is_configured()
    onAboutToShow: {
        configuring = !Security.is_configured()
        pwInput.text = ""
        confirmInput.text = ""
        errorLabel.text = ""
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        Text {
            text: dialog.configuring
                  ? "Crea tu clave maestra (primer uso)"
                  : "Desbloquear edición"
            font.pixelSize: 15
            font.weight: Font.DemiBold
            color: T.text
        }
        Text {
            Layout.fillWidth: true
            text: dialog.configuring
                  ? "La clave protege inventario, catálogo y ajustes. " +
                    "Se guarda con hash PBKDF2-SHA256 (nunca en claro)."
                  : "Introduce la clave maestra para editar inventario, " +
                    "catálogo y ajustes."
            font.pixelSize: 12
            color: T.textSec
            wrapMode: Text.WordWrap
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Clave maestra"; font.pixelSize: 12; color: T.textSec }
            Field {
                id: pwInput
                objectName: "lockPw"
                Layout.fillWidth: true
                echoMode: TextInput.Password
                onAccepted: dialog.tryUnlock()
            }
        }
        ColumnLayout {
            visible: dialog.configuring
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Confirmar clave"; font.pixelSize: 12; color: T.textSec }
            Field {
                id: confirmInput
                objectName: "lockConfirm"
                Layout.fillWidth: true
                echoMode: TextInput.Password
                onAccepted: dialog.tryUnlock()
            }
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
                text: dialog.configuring ? "Crear clave" : "Desbloquear"
                onClicked: dialog.tryUnlock()
            }
        }
    }

    function tryUnlock() {
        if (dialog.configuring) {
            var r = Security.configure(pwInput.text, confirmInput.text)
            if (r.ok) {
                Bridge.notify("Clave creada", "Modo edición desbloqueado.", "success")
                dialog.close()
            } else {
                errorLabel.text = r.message || "No se pudo crear la clave."
            }
        } else {
            var u = Security.unlock(pwInput.text)
            if (u.ok) {
                Bridge.notify("Modo edición", u.message || "Desbloqueado", "success")
                dialog.close()
            } else if (u.wait > 0) {
                errorLabel.text = u.message || "Espera " + Math.ceil(u.wait) + " s."
            } else {
                errorLabel.text = u.message || "Clave incorrecta."
            }
        }
    }
}
