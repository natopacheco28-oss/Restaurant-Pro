import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Comanda (F2) desde Ventas: elige un producto del catálogo (o un concepto
   libre con precio), lo agrega al TICKET ACTUAL y lo envía a COCINA. */
C.Dialog {
    id: dialog
    width: 430
    standardButtons: C.Dialog.NoButton

    function openDialog() {
        productCombo.currentIndex = -1
        qtyInput.text = "1"
        priceInput.text = ""
        noteInput.text = ""
        priceLabel.visible = false
        if (typeof Catalog !== "undefined") Catalog.refresh()
        open()
        productCombo.forceActiveFocus()
    }

    function _pickProduct() {
        var row = Catalog.products.rows[productCombo.currentIndex]
        if (row) {
            priceInput.text = Number(row.price).toFixed(2)
            priceLabel.visible = true
        } else {
            priceInput.text = ""
            priceLabel.visible = false
        }
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        Text {
            text: "Comanda — catálogo"
            font.pixelSize: 15
            font.weight: Font.DemiBold
            color: T.text
        }
        Text {
            Layout.fillWidth: true
            text: "La partida se agrega al ticket actual y al mismo tiempo " +
                  "se envía a la pantalla de Cocina."
            font.pixelSize: 12
            color: T.textSec
            wrapMode: Text.WordWrap
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Producto del catálogo"; font.pixelSize: 12; color: T.textSec }
            Combo {
                id: productCombo
                objectName: "productCombo"
                Layout.fillWidth: true
                model: Catalog.products
                textRole: "name"
                placeholderText: "— Concepto libre (escribe precio) —"
                onActivated: dialog._pickProduct()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.preferredWidth: 90
                spacing: 4
                Text { text: "Cantidad"; font.pixelSize: 12; color: T.textSec }
                Field {
                    id: qtyInput
                    objectName: "comandaQty"
                    Layout.fillWidth: true
                    text: "1"
                    validator: DoubleValidator { bottom: 0.001; decimals: 3 }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text {
                    id: priceLabel
                    text: "Precio unitario (editable)"; font.pixelSize: 12; color: T.textSec
                }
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
            Field { id: noteInput; objectName: "comandaNote"; Layout.fillWidth: true; placeholderOverride: "Ej. sin cebolla" }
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
            AppButton { variant: "ghost"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: "Agregar y enviar a cocina"
                onClicked: {
                    errorLabel.text = ""
                    var row = Catalog.products.rows[productCombo.currentIndex]
                    var name = row ? row.name : ""
                    var price = Number(priceInput.text || 0)
                    // Si no escribió precio y eligió un producto del menú,
                    // usa el precio del catálogo.
                    if (row && price <= 0)
                        price = Number(row.price || 0)
                    var qty = Number(qtyInput.text || 0)
                    var note = noteInput.text.trim()
                    if (!name && price <= 0) {
                        errorLabel.text = "Elige un producto del catálogo o escribe el precio del concepto libre."
                        return
                    }
                    if (qty <= 0) {
                        errorLabel.text = "La cantidad debe ser mayor a 0."
                        return
                    }
                    if (!name) {
                        if (price <= 0) {
                            errorLabel.text = "El precio debe ser mayor a 0 para un concepto libre."
                            return
                        }
                    }
                    // 1) al ticket actual
                    var r1 = Pos.add_comanda(name || note || "Concepto", qty,
                                             price, note)
                    if (!r1.ok) {
                        errorLabel.text = r1.message || "No se pudo agregar al ticket."
                        return
                    }
                    // 2) a cocina (comanda por red, igual que la APK)
                    var r2 = Comandas.create_comanda({
                        waiter: "",
                        table: "",
                        note: note,
                        items: [{ name: name || note || "Concepto",
                                  qty: qty, note: note }]
                    })
                    Bridge.notify("Comanda enviada",
                        (r2.ok ? ("Cocina recibió la comanda " +
                                  (r2.folio ? ("#" + r2.folio) : ""))
                               : (r2.message || "Cocina no disponible")) +
                        " · " + name + " al ticket",
                        r2.ok ? "success" : "warning")
                    dialog.close()
                }
            }
        }
    }
}
