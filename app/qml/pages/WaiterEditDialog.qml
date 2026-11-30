import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Editar personal: nombre, rol (mesero/cocina) y PIN de acceso APK. */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    property int waiterId: 0
    property string waiterName: ""

    function openFor(id, name, hasPin, role) {
        waiterId = id
        waiterName = name
        nameInput.text = name
        roleCombo.currentIndex = (String(role) === "cocina") ? 1 : 0
        pinInput.text = ""
        pinNote.text = hasPin
                ? "Tiene PIN. Escribe uno nuevo para cambiarlo o deja el " +
                  "campo «Quitar PIN» marcado para conservarlo."
                : "Sin PIN: la APK solo necesita el nombre. Asigna uno de " +
                  "4–6 dígitos para mayor control."
        keepPin.checked = hasPin
        open()
        nameInput.forceActiveFocus()
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        Text {
            text: "Editar personal — " + dialog.waiterName
            font.pixelSize: 15
            font.weight: Font.DemiBold
            color: T.text
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Nombre"; font.pixelSize: 12; color: T.textSec }
            Field { id: nameInput; Layout.fillWidth: true }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Rol"; font.pixelSize: 12; color: T.textSec }
            Combo {
                id: roleCombo
                Layout.fillWidth: true
                model: ["Mesero", "Cocina"]
            }
        }

        CheckBox {
            id: keepPin
            text: "Conservar el PIN actual"
            font.pixelSize: 12
        }
        ColumnLayout {
            Layout.fillWidth: true
            visible: !keepPin.checked
            spacing: 4
            Text {
                text: "PIN nuevo (4–6 dígitos); vacío = sin PIN"
                font.pixelSize: 12; color: T.textSec
            }
            Field {
                id: pinInput
                Layout.fillWidth: true
                placeholderOverride: "Ej. 1234"
                validator: IntValidator { bottom: 0; top: 999999 }
            }
        }
        Text {
            id: pinNote
            Layout.fillWidth: true
            font.pixelSize: 11
            color: T.textSec
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: "Guardar cambios"
                onClicked: {
                    var r1 = Waiters.rename_waiter(dialog.waiterId,
                                                   nameInput.text.trim(),
                                                   roleCombo.currentIndex === 1
                                                           ? "cocina"
                                                           : "mesero")
                    if (!r1.ok) {
                        Bridge.notify("Personal", r1.message || "", "error")
                        return
                    }
                    var r2 = { ok: true, message: "" }
                    if (!keepPin.checked)
                        r2 = Waiters.set_pin(dialog.waiterId, pinInput.text.trim())
                    Bridge.notify("Personal",
                                  r2.ok ? r1.message : (r1.message + " · " + r2.message),
                                  r2.ok ? "success" : "error")
                    if (r2.ok) dialog.close()
                }
            }
        }
    }
}
