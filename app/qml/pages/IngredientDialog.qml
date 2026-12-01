import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Alta/edición de insumo. El stock SOLO se modifica con movimientos. */
DialogWindow {
    id: dialog
    preferredWidth: 520
    standardButtons: C.Dialog.NoButton

    property int editingId: 0
    property real currentStock: 0

    function openFor(id) {
        editingId = id ? id : 0
        typeCombo.model = Inventory.type_options()
        if (editingId) {
            var row = Inventory.ingredients.rows.find(
                function (r) { return r.id === editingId })
            if (row) {
                nameInput.text = row.name
                unitInput.editText = row.unit
                minInput.text = String(row.min_stock)
                idealInput.text = String(row.ideal_stock)
                costInput.text = String(row.cost)
                warnInput.text = String(row.warning_days)
                supplierInput.text = row.supplier || ""
                typeCombo.editText = row.itype || ""
                currentStock = row.stock
            }
        } else {
            nameInput.text = ""
            unitInput.editText = "pza"
            minInput.text = "0"
            idealInput.text = "0"
            costInput.text = "0"
            warnInput.text = "0"
            supplierInput.text = ""
            typeCombo.editText = ""
            currentStock = 0
        }
        open()
        nameInput.forceActiveFocus()
    }

    function saveIngredient() {
        var r = Inventory.save_ingredient({
            id: dialog.editingId || 0,
            name: nameInput.text,
            unit: unitInput.editText.length > 0
                  ? unitInput.editText : "pza",
            itype: typeCombo.editText,
            min_stock: Number(minInput.text || 0),
            ideal_stock: Number(idealInput.text || 0),
            cost: Number(costInput.text || 0),
            warning_days: Number(warnInput.text || 0),
            supplier: supplierInput.text,
            stock: 0
        })
        Bridge.notify(r.ok ? "Listo" : "Error", r.message || "",
                      r.ok ? "success" : "error")
        if (r.ok) dialog.close()
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Nombre"; font.pixelSize: 12; color: T.textSec }
                Field { id: nameInput; objectName: "ingredientName"; Layout.fillWidth: true; placeholderOverride: "Ej. Harina de maiz" }
            }
            ColumnLayout {
                Layout.preferredWidth: 100
                spacing: 4
                Text { text: "Unidad"; font.pixelSize: 12; color: T.textSec }
                Combo {
                    id: unitInput
                    Layout.fillWidth: true
                    editable: true
                    model: ["pza", "kg", "g", "L", "ml", "paq", "caja"]
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Tipo de insumo"; font.pixelSize: 12; color: T.textSec }
                Combo {
                    id: typeCombo
                    objectName: "ingredientType"
                    Layout.fillWidth: true
                    editable: true
                    model: Inventory.type_options()
                }
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: 8
            rowSpacing: 8

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Stock mínimo"; font.pixelSize: 12; color: T.textSec }
                Field { id: minInput; Layout.fillWidth: true; validator: DoubleValidator { bottom: 0; decimals: 3 } }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Stock ideal"; font.pixelSize: 12; color: T.textSec }
                Field { id: idealInput; Layout.fillWidth: true; validator: DoubleValidator { bottom: 0; decimals: 3 } }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Costo unitario"; font.pixelSize: 12; color: T.textSec }
                Field { id: costInput; Layout.fillWidth: true; validator: DoubleValidator { bottom: 0; decimals: 4 } }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Días de aviso de caducidad"; font.pixelSize: 12; color: T.textSec }
                Field { id: warnInput; Layout.fillWidth: true; validator: IntValidator { bottom: 0; top: 999 } }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Proveedor"; font.pixelSize: 12; color: T.textSec }
            Field { id: supplierInput; Layout.fillWidth: true; placeholderOverride: "Ej. Distribuidora del centro" }
        }

        Text {
            visible: dialog.editingId > 0
            text: "Stock actual: " + Number(dialog.currentStock)
                  .toLocaleString(Qt.locale(), "f", 3) +
                  " — se modifica SOLO con movimientos (kardex)."
            font.pixelSize: 11
            color: T.textSec
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                objectName: "ingredientSaveBtn"
                text: dialog.editingId ? "Guardar cambios" : "Crear insumo"
                onClicked: dialog.saveIngredient()
            }
        }
    }
}
