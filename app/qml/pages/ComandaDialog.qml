import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Comanda libre: nombre, cantidad, precio y nota → ticket actual. */
C.Dialog {
    id: dialog
    width: 400
    standardButtons: C.Dialog.NoButton

    ColumnLayout {
        width: parent.width
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Nombre del concepto"; font.pixelSize: 12; color: T.textSec }
                Field { id: nameInput; Layout.fillWidth: true; placeholderOverride: "Ej. Media orden de tacos" }
            }
            ColumnLayout {
                Layout.preferredWidth: 90
                spacing: 4
                Text { text: "Cantidad"; font.pixelSize: 12; color: T.textSec }
                Field {
                    id: qtyInput
                    Layout.fillWidth: true
                    text: "1"
                    validator: DoubleValidator { bottom: 0.001; decimals: 3 }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Precio unitario"; font.pixelSize: 12; color: T.textSec }
                Field {
                    id: priceInput
                    Layout.fillWidth: true
                    placeholderOverride: "0.00"
                    validator: DoubleValidator { bottom: 0; decimals: 2 }
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Nota para cocina"; font.pixelSize: 12; color: T.textSec }
            Field { id: noteInput; Layout.fillWidth: true; placeholderOverride: "Ej. sin cebolla" }
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "ghost"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: "Agregar al ticket"
                onClicked: {
                    var r = Pos.add_comanda(nameInput.text, Number(qtyInput.text || 0),
                                            Number(priceInput.text || 0), noteInput.text)
                    if (r.ok) { dialog.close(); nameInput.text = ""; priceInput.text = ""; noteInput.text = "" }
                    else Bridge.notify("Comanda inválida", r.message || "Revise los datos", "error")
                }
            }
        }
    }
}
