import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Alta/edición de un cliente: nombre, teléfono y notas. */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    property int customerId: 0
    property string customerName: ""

    function openFor(id) {
        dialog.customerId = id || 0
        if (dialog.customerId > 0) {
            var c = Clients.get_customer(dialog.customerId)
            if (c.ok) {
                nameInput.text = c.name
                phoneInput.text = c.phone
                notesInput.text = c.notes
                dialog.customerName = c.name
            }
        } else {
            nameInput.text = ""
            phoneInput.text = ""
            notesInput.text = ""
            dialog.customerName = ""
        }
        open()
        nameInput.forceActiveFocus()
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        Text {
            text: dialog.customerId > 0
                  ? "Editar cliente — " + dialog.customerName
                  : "Nuevo cliente"
            font.pixelSize: 15
            font.weight: Font.DemiBold
            color: T.text
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Nombre"; font.pixelSize: 12; color: T.textSec }
            Field { id: nameInput; Layout.fillWidth: true; placeholderOverride: "Ej. Ana López" }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Teléfono"; font.pixelSize: 12; color: T.textSec }
            Field { id: phoneInput; Layout.fillWidth: true; placeholderOverride: "Ej. 9611234567" }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Notas"; font.pixelSize: 12; color: T.textSec }
            Field { id: notesInput; Layout.fillWidth: true; placeholderOverride: "Preferencias, alergias…" }
        }

        Text {
            Layout.fillWidth: true
            text: "Al vender, el cliente acumula puntos si la fidelidad está activa (Ajustes → Seguridad)."
            font.pixelSize: 11
            color: T.textSec
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: dialog.customerId > 0 ? "Guardar cambios" : "Registrar cliente"
                onClicked: {
                    var r
                    if (dialog.customerId > 0)
                        r = Clients.update_customer(dialog.customerId,
                                                    nameInput.text.trim(),
                                                    phoneInput.text.trim(),
                                                    notesInput.text.trim())
                    else
                        r = Clients.register(nameInput.text.trim(),
                                             phoneInput.text.trim(),
                                             notesInput.text.trim())
                    Bridge.notify("Clientes", r.message || "",
                                  r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
        }
    }
}
