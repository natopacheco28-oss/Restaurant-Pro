import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Registrar movimiento de almacén: entrada (con lote y caducidad),
 * salida, merma (con motivo) y ajuste. Delega todo al servicio kardex.
 */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    property string mtype: "entrada"

    function openFor(type) {
        mtype = type || "entrada"
        typeCombo.currentIndex = 0
        for (var i = 0; i < typeCombo.model.length; i++) {
            if (typeCombo.model[i].value === dialog.mtype)
                typeCombo.currentIndex = i
        }
        ingCombo.model = Inventory.ingredient_options()
        ingCombo.currentIndex = ingCombo.model.length > 0 ? 0 : -1
        qtyInput.text = ""
        costInput.text = ""
        supplierInput.text = ""
        reasonCombo.currentIndex = -1
        reasonCombo.editText = ""
        noteInput.text = ""
        expInput.text = ""
        lotInput.text = ""
        open()
        qtyInput.forceActiveFocus()
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.preferredWidth: 160
                spacing: 4
                Text { text: "Tipo de movimiento"; font.pixelSize: 12; color: T.textSec }
                Combo {
                    id: typeCombo
                    Layout.fillWidth: true
                    model: Inventory.movementTypes.rows
                    textRole: "label"
                    onCurrentIndexChanged: {
                        if (currentIndex >= 0 && model[currentIndex])
                            dialog.mtype = model[currentIndex].value
                    }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Insumo"; font.pixelSize: 12; color: T.textSec }
                Combo { id: ingCombo; Layout.fillWidth: true; textRole: "label" }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Cantidad"; font.pixelSize: 12; color: T.textSec }
                Field {
                    id: qtyInput
                    Layout.fillWidth: true
                    placeholderOverride: "0"
                    validator: DoubleValidator { bottom: 0.0001; decimals: 3 }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text {
                    text: "Costo unitario" + (dialog.mtype === "entrada" ? "" : " (opcional)")
                    font.pixelSize: 12; color: T.textSec
                }
                Field {
                    id: costInput
                    Layout.fillWidth: true
                    placeholderOverride: "0.00"
                    validator: DoubleValidator { bottom: 0; decimals: 4 }
                }
            }
        }

        RowLayout {
            visible: dialog.mtype === "entrada"
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Fecha de caducidad (opcional)"; font.pixelSize: 12; color: T.textSec }
                Field {
                    id: expInput
                    Layout.fillWidth: true
                    placeholderOverride: "AAAA-MM-DD"
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Número de lote (opcional)"; font.pixelSize: 12; color: T.textSec }
                Field { id: lotInput; Layout.fillWidth: true; placeholderOverride: "Automático" }
            }
        }

        ColumnLayout {
            visible: dialog.mtype === "merma"
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Motivo de la merma"; font.pixelSize: 12; color: T.textSec }
            Combo {
                id: reasonCombo
                Layout.fillWidth: true
                editable: true
                model: Inventory.mermaReasons.rows
                textRole: "label"
            }
        }

        RowLayout {
            visible: dialog.mtype === "entrada" || dialog.mtype === "salida"
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Proveedor (opcional)"; font.pixelSize: 12; color: T.textSec }
                Field { id: supplierInput; Layout.fillWidth: true }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Nota (opcional)"; font.pixelSize: 12; color: T.textSec }
            Field { id: noteInput; Layout.fillWidth: true; placeholderOverride: "Detalle del movimiento" }
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: "Registrar movimiento"
                onClicked: {
                    var opt = ingCombo.model[ingCombo.currentIndex]
                    if (!opt) {
                        Bridge.notify("Falta insumo", "Elige un insumo.", "warning")
                        return
                    }
                    var r = Inventory.register_movement(
                        opt.value, dialog.mtype, Number(qtyInput.text || 0),
                        noteInput.text,
                        costInput.text, supplierInput.text, "",
                        dialog.mtype === "merma"
                            ? (reasonCombo.editText.length > 0
                               ? reasonCombo.editText : reasonCombo.currentText)
                            : "",
                        dialog.mtype === "entrada" ? expInput.text : "",
                        dialog.mtype === "entrada" ? lotInput.text : "")
                    Bridge.notify(r.ok ? "Movimiento registrado" : "Error",
                                  r.message || (r.ok ? "" : ""),
                                  r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
        }
    }
}
