import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Comanda manual hacia la cocina desde el PC (probar sin APK).
   Usada por la página Cocina. */
C.Dialog {
    id: dialog
    width: 420
    standardButtons: C.Dialog.NoButton

    ListModel { id: itemModel }

    function _addRow() {
        itemModel.append({ name: "", qty: 1, note: "" })
    }

    function _addCatalogProduct() {
        var row = Catalog.products.rows[catalogPick.currentIndex]
        if (!row) {
            Bridge.notify("Comanda", "Elige un producto del catálogo.", "error")
            return
        }
        var qty = parseInt(catalogQty.text || "1") || 1
        itemModel.append({ name: row.name, qty: qty, note: "" })
        catalogPick.currentIndex = -1
        catalogQty.text = "1"
    }

    onAboutToShow: {
        waiterInput.text = ""
        tableInput.text = ""
        noteInput.text = ""
        selectedCustomerId = 0
        selectedCustomerPoints = 0
        clientCombo.currentIndex = -1
        newClientName.text = ""
        newClientPhone.text = ""
        newClientArea.visible = false
        if (SettingsCtl.loyaltyEnabled) Clients.refresh()
        catalogPick.currentIndex = -1
        catalogQty.text = "1"
        if (typeof Catalog !== "undefined") Catalog.refresh()
        itemModel.clear()
        _addRow()
        _addRow()
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                spacing: 4
                Text { text: "Mesero"; font.pixelSize: 12; color: T.textSec }
                Field { id: waiterInput; objectName: "manualWaiter"; Layout.fillWidth: true }
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                spacing: 4
                Text { text: "Mesa"; font.pixelSize: 12; color: T.textSec }
                Field { id: tableInput; objectName: "manualTable"; Layout.fillWidth: true }
            }
        }

        // ── Producto del catálogo (igual que la APK de mesero) ──
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 3
                spacing: 4
                Text { text: "Producto del catálogo"; font.pixelSize: 12; color: T.textSec }
                Combo {
                    id: catalogPick
                    objectName: "catalogPick"
                    Layout.fillWidth: true
                    model: Catalog.products
                    textRole: "name"
                    placeholderText: "Elige del menú…"
                }
            }
            ColumnLayout {
                Layout.preferredWidth: 56
                spacing: 4
                Text { text: "Cant."; font.pixelSize: 12; color: T.textSec }
                Field {
                    id: catalogQty
                    objectName: "catalogQty"
                    Layout.fillWidth: true
                    text: "1"
                    validator: IntValidator { bottom: 1; top: 99 }
                }
            }
            AppButton {
                Layout.alignment: Qt.AlignBottom
                text: "＋ Agregar"
                onClicked: dialog._addCatalogProduct()
            }
        }

        Repeater {
            model: itemModel
            delegate: RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Field {
                    Layout.fillWidth: true
                    text: model.name
                    placeholderOverride: "Producto"
                    onTextChanged: itemModel.set(index, { "name": text })
                }
                Field {
                    Layout.preferredWidth: 46
                    text: model.qty
                    validator: IntValidator { bottom: 1; top: 99 }
                    onTextChanged: itemModel.set(index, { "qty": parseInt(text || "1") })
                }
                IconButton {
                    width: 24; height: 24; glyph: "✕"; glyphColor: T.danger
                    onClicked: if (itemModel.count > 1) itemModel.remove(index)
                }
            }
        }

        AppButton {
            variant: "ghost"
            iconText: "＋"
            text: "Concepto libre (escribir nombre)"
            onClicked: dialog._addRow()
        }

        // ===== Cliente con puntos de fidelidad (Ajustes → Seguridad) =====
        ColumnLayout {
            Layout.fillWidth: true
            visible: SettingsCtl.loyaltyEnabled
            spacing: 6

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Cliente (puntos)"; font.pixelSize: 12; color: T.textSec }
                Combo {
                    id: clientCombo
                    objectName: "clientCombo"
                    Layout.fillWidth: true
                    model: Clients.customers
                    textRole: "label"
                    placeholderText: "Sin cliente"
                    onActivated: dialog._pickClient()
                }
                Text {
                    Layout.fillWidth: true
                    visible: dialog.selectedCustomerId > 0
                    text: "👤 " + Clients.customer_at(clientCombo.currentIndex).name +
                          " · " + dialog.selectedCustomerPoints + " pts acumulados"
                    font.pixelSize: 12
                    color: T.success
                }
            }
            RowLayout {
                id: newClientArea
                objectName: "newClientArea"
                Layout.fillWidth: true
                visible: false
                spacing: 6
                Field {
                    id: newClientName
                    objectName: "newClientName"
                    Layout.fillWidth: true
                    Layout.preferredWidth: 2
                    placeholderOverride: "Nombre del cliente nuevo"
                }
                Field {
                    id: newClientPhone
                    objectName: "newClientPhone"
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    placeholderOverride: "Teléfono"
                }
                AppButton {
                    text: "Registrar"
                    onClicked: {
                        var r = Clients.register(newClientName.text, newClientPhone.text)
                        Bridge.notify("Cliente", r.message || "", r.ok ? "success" : "error")
                        if (r.ok) {
                            Clients.refresh()
                            newClientArea.visible = false
                            newClientName.text = ""
                            newClientPhone.text = ""
                        }
                    }
                }
            }
            AppButton {
                Layout.fillWidth: true
                variant: "ghost"
                text: newClientArea.visible ? "Cancelar registro" : "＋ Registrar cliente nuevo"
                onClicked: {
                    newClientArea.visible = !newClientArea.visible
                    if (newClientArea.visible) newClientName.forceActiveFocus()
                }
            }
        }

        Field {
            id: noteInput
            Layout.fillWidth: true
            placeholderOverride: "Nota para la cocina (opcional)"
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "ghost"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: "Enviar a cocina"
                onClicked: {
                    var items = []
                    for (var i = 0; i < itemModel.count; i++) {
                        var it = itemModel.get(i)
                        if (String(it.name).trim().length > 0)
                            items.push({ name: it.name, qty: it.qty, note: it.note })
                    }
                    var r = Comandas.create_comanda({
                        waiter: waiterInput.text,
                        table: tableInput.text,
                        note: noteInput.text,
                        items: items,
                        customer_id: dialog.selectedCustomerId
                    })
                    Bridge.notify("Comanda", r.message || "",
                                  r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
        }
    }
}
