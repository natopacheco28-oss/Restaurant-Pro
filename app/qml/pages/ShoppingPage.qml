import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Compras: listas de compras (sugeridas o manuales), renglones,
 * conversión a entradas de almacén e impresión de la lista.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property int selectedList: 0

    onSelectedListChanged: Inventory.open_list(selectedList)

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.cardGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Compras"
            subtitle: "Sugerencias por stock mínimo, listas y conversión a entradas"
            AppButton {
                variant: "secondary"
                iconName: "printer"
                text: "Imprimir lista"
                onClicked: {
                    var r = Inventory.print_shopping_list()
                    Bridge.notify("Impresión", r.message || (r.ok ? "Enviada" : ""),
                                  r.ok ? "success" : "error")
                }
            }
            AppButton {
                iconName: "sparkles"
                text: "Generar sugerida"
                enabled: Security.unlocked
                onClicked: {
                    var r = Inventory.generate_suggested()
                    Bridge.notify("Lista de compras", r.message || "",
                                  r.ok ? "success" : "error")
                    if (r.ok && r.id) page.selectedList = r.id
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14

            // ---------- listas ----------
            Card {
                title: "Listas"
                Layout.preferredWidth: 320
                Layout.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    DataTable {
                        id: listsTable
                        emptyIcon: "clipboard-list"
                        emptyTitle: "Sin listas de compra"
                        emptyDetail: "Pulsa «Generar sugerida» para crear una según el stock mínimo."
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Inventory.lists
                        columns: [
                            { title: "Creada", role: "created_at", w: 2 },
                            { title: "Nota", role: "note", w: 2.6 },
                            { title: "Estado", role: "status", w: 1.6, type: "badge", align: "center" }
                        ]
                        onRowClicked: function (index) {
                            page.selectedList = Inventory.lists.rows[index].id
                        }
                        onActionClicked: function (index, act) { /* sin acciones */ }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        AppButton {
                            variant: "secondary"
                            text: "Convertir a entradas"
                            enabled: page.selectedList > 0 && Security.unlocked
                            onClicked: convertDialog.open()
                        }
                        IconButton {
                            iconName: "trash-2"
                            tip: "Eliminar lista"
                            enabled: page.selectedList > 0 && Security.unlocked
                            iconColor: T.danger
                            onClicked: deleteListDialog.openFor(page.selectedList)
                        }
                    }
                }
            }

            // ---------- renglones ----------
            Card {
                title: page.selectedList > 0
                       ? "Renglones de la lista #" + page.selectedList
                       : "Renglones"
                subtitle: page.selectedList > 0 ? "Marca lo ya comprado" : "Selecciona una lista"
                Layout.fillWidth: true
                Layout.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    DataTable {
                        emptyIcon: "shopping-cart"
                        emptyTitle: "Sin renglones"
                        emptyDetail: "Selecciona una lista o agrega insumos con el formulario de abajo."
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Inventory.listItems
                        columns: [
                            { title: "Insumo", role: "name", w: 2.6 },
                            { title: "Cantidad", role: "quantity", w: 1.2, fmt: "qty", align: "right" },
                            { title: "Unidad", role: "unit", w: 0.9 },
                            { title: "Proveedor", role: "supplier", w: 1.8 },
                            { title: "Costo est.", role: "estimated_cost", w: 1.3, fmt: "money", align: "right" },
                            { title: "Comprado", role: "checked", w: 1.1, type: "badge", align: "center" },
                            { title: "", role: "item_id", w: 0.9, type: "actions", act: "delete" }
                        ]
                        onActionClicked: function (index, act) {
                            if (act === "delete") {
                                var r = Inventory.remove_list_item(
                                    Inventory.listItems.rows[index].item_id)
                                if (r.ok) Inventory.open_list(page.selectedList)
                            }
                        }
                        onRowClicked: function (index) {
                            // alterna comprado con clic sobre la fila
                            var row = Inventory.listItems.rows[index]
                            var r = Inventory.toggle_list_item(row.item_id)
                            if (r.ok) Inventory.open_list(page.selectedList)
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Field {
                            id: itemName
                            Layout.fillWidth: true
                            placeholderOverride: "Insumo a comprar…"
                        }
                        Field {
                            id: itemQty
                            Layout.preferredWidth: 80
                            placeholderOverride: "Cant."
                            validator: DoubleValidator { bottom: 0.001; decimals: 3 }
                        }
                        Combo {
                            id: itemUnit
                            Layout.preferredWidth: 90
                            editable: true
                            model: ["pza", "kg", "g", "L", "ml", "paq", "caja"]
                        }
                        Field {
                            id: itemSupplier
                            Layout.preferredWidth: 170
                            placeholderOverride: "Proveedor"
                        }
                        AppButton {
                            iconName: "plus"
                            text: "Agregar"
                            enabled: page.selectedList > 0 && Security.unlocked
                            onClicked: {
                                var r = Inventory.add_list_item(
                                    page.selectedList, itemName.text,
                                    Number(itemQty.text || 0),
                                    itemUnit.editText.length > 0
                                        ? itemUnit.editText : "pza",
                                    itemSupplier.text)
                                Bridge.notify(r.ok ? "Renglón agregado" : "Error",
                                              r.message || "",
                                              r.ok ? "success" : "error")
                                if (r.ok) { itemName.text = ""; itemQty.text = ""; itemSupplier.text = "" }
                            }
                        }
                    }
                }
            }
        }
    }

    ConfirmDialog {
        id: convertDialog
        message: "Se registrará una ENTRADA de almacén por cada renglón no " +
                 "comprado de la lista, y la lista quedará marcada como " +
                 "convertida. ¿Continuar?"
        onConfirmed: {
            var r = Inventory.convert_list(page.selectedList, "Gerente")
            Bridge.notify("Conversión", r.message || "", r.ok ? "success" : "error")
        }
    }

    ConfirmDialog {
        id: deleteListDialog
        property int targetId: 0
        function openFor(id) {
            targetId = id
            message = "¿Eliminar la lista de compras #" + id + "?"
            open()
        }
        onConfirmed: {
            var r = Inventory.delete_list(targetId)
            Bridge.notify(r.ok ? "Lista eliminada" : "Error", r.message || "",
                          r.ok ? "success" : "error")
            if (r.ok && page.selectedList === targetId) page.selectedList = 0
        }
    }
}
