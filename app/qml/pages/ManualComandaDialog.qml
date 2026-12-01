import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Comanda manual hacia la cocina desde el PC (probar sin APK).
   Usada por la página Cocina.
   - PRODUCTO del catálogo con coincidencias al escribir (o concepto libre).
   - CLIENTE registrado (autocompletado) o nuevo (alta automática al enviar). */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    property int selectedCustomerId: 0
    property int selectedCustomerPoints: 0

    ListModel { id: itemModel }

    function _addRow() {
        itemModel.append({ name: "", qty: 1, note: "" })
    }

    function _addCatalogProduct() {
        var name = productField.text.trim()
        if (name.length === 0) {
            Bridge.notify("Comanda",
                          "Escribe o elige un producto del catálogo.", "error")
            return
        }
        var qty = parseInt(qtyField.text || "1") || 1
        itemModel.append({ name: name, qty: qty, note: "" })
        productField.clear()
        qtyField.text = "1"
    }


    function _waiterRows() {
        var out = []
        var rws = Waiters.waiters.rows
        for (var i = 0; i < rws.length; i++) {
            var r = rws[i]
            if (Number(r.active) !== 1) continue
            if (r.role && String(r.role) !== "mesero") continue
            out.push({ id: r.id, label: r.name, text: r.name, search: "" })
        }
        return out
    }

    function _productRows() {
        var out = []
        var rws = Catalog.products.rows
        for (var i = 0; i < rws.length; i++) {
            var r = rws[i]
            out.push({
                id: r.id,
                label: r.name,
                text: r.name,
                search: String(r.category_name || ""),
                price: Number(r.price || 0)
            })
        }
        return out
    }

    function _clientRows() {
        var out = []
        var rws = Clients.customers.rows
        for (var i = 0; i < rws.length; i++) {
            var r = rws[i]
            out.push({
                id: r.id,
                label: r.name
                       + (r.phone ? " (" + r.phone + ")" : "")
                       + (SettingsCtl.loyaltyEnabled
                          ? " — " + r.points + " pts" : ""),
                text: r.name,
                search: String(r.phone || ""),
                points: r.points
            })
        }
        return out
    }

    // Mesa sugerida al abrir (p. ej. desde la página Mesas); se consume al abrir
    property string presetTable: ""
    function openForTable(name) { presetTable = String(name || ""); open() }

    onAboutToShow: {
        waiterField.clear()
        tableInput.text = presetTable
        presetTable = ""
        noteInput.text = ""
        selectedCustomerId = 0
        selectedCustomerPoints = 0
        clientField.clear()
        productField.clear()
        qtyField.text = "1"
        Clients.refresh()
        Catalog.refresh()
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
                SuggestField {
                    id: waiterField
                    objectName: "manualWaiter"
                    Layout.fillWidth: true
                    placeholderText: "Ej. Ana… (elige o escribe)"
                    rows: dialog._waiterRows()
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                spacing: 4
                Text { text: "Mesa"; font.pixelSize: 12; color: T.textSec }
                Field { id: tableInput; objectName: "manualTable"; Layout.fillWidth: true }
            }
        }

        // ── Producto del catálogo: escribe para filtrar o elige ──
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text {
                    text: "Producto del catálogo (escribe para filtrar)"
                    font.pixelSize: 12; color: T.textSec
                }
                SuggestField {
                    id: productField
                    objectName: "catalogPick"
                    Layout.fillWidth: true
                    placeholderText: "Ej. Tacos… o concepto libre"
                    rows: dialog._productRows()
                }
            }
            ColumnLayout {
                Layout.preferredWidth: 56
                spacing: 4
                Text { text: "Cant."; font.pixelSize: 12; color: T.textSec }
                Field {
                    id: qtyField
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
                    width: 24; height: 24; iconName: "x"; iconColor: T.danger
                    onClicked: if (itemModel.count > 1) itemModel.remove(index)
                }
            }
        }

        AppButton {
            variant: "secondary"
            iconName: "plus"
            text: "Concepto libre (escribir nombre)"
            onClicked: dialog._addRow()
        }

        // ── Cliente: registrado (autocompletado) o nuevo (alta automática) ──
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text {
                text: "Cliente (elige registrado o escribe su nombre)"
                font.pixelSize: 12; color: T.textSec
            }
            SuggestField {
                id: clientField
                objectName: "manualClient"
                Layout.fillWidth: true
                placeholderText: SettingsCtl.loyaltyEnabled
                                 ? "Ej. María… — registrado o nuevo (puntos)"
                                 : "Ej. María… — registrado o nuevo"
                rows: dialog._clientRows()
                onPicked: function (row) {
                    dialog.selectedCustomerId = Number(row.id || 0)
                    dialog.selectedCustomerPoints = Number(row.points || 0)
                }
            }
            Text {
                Layout.fillWidth: true
                visible: clientField.text.trim().length >= 2
                         && clientField.pickedId === 0
                text: clientField.text.trim() +
                      " se registrará en automático al enviar."
                font.pixelSize: 12
                color: T.textSec
                wrapMode: Text.WordWrap
            }
            Text {
                Layout.fillWidth: true
                visible: clientField.pickedId > 0
                text: clientField.text +
                      (SettingsCtl.loyaltyEnabled
                       ? " · " + dialog.selectedCustomerPoints + " pts acumulados"
                       : " · cliente registrado")
                font.pixelSize: 12
                color: T.success
                wrapMode: Text.WordWrap
            }
        }

        Field {
            id: noteInput
            Layout.fillWidth: true
            placeholderOverride: "Nota para la cocina (opcional)"
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton {
                variant: "secondary"
                text: "Cancelar"
                onClicked: dialog.reject()
            }
            AppButton {
                text: "Enviar a cocina"
                onClicked: {
                    var items = []
                    for (var i = 0; i < itemModel.count; i++) {
                        var it = itemModel.get(i)
                        if (String(it.name).trim().length > 0)
                            items.push({ name: it.name, qty: it.qty, note: it.note })
                    }
                    if (items.length === 0) {
                        Bridge.notify("Comanda",
                                      "Agrega al menos un producto.", "error")
                        return
                    }
                    // Cliente: elegido del autocompletado o ALTA AUTOMÁTICA
                    var custId = clientField.pickedId
                    var custName = clientField.text.trim()
                    var newClient = false
                    if (custId === 0 && custName.length >= 2) {
                        var rc = Clients.register(custName, "")
                        if (rc.ok) {
                            custId = rc.customer.id
                            newClient = true
                            Clients.refresh()
                        }
                    }
                    var r = Comandas.create_comanda({
                        waiter: waiterInput.text,
                        table: tableInput.text,
                        note: noteInput.text,
                        items: items,
                        customer_id: custId
                    })
                    Bridge.notify("Comanda",
                        (r.message || "") +
                        (newClient ? " · cliente «" + custName + "» registrado"
                                   : ""),
                        r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
        }
    }
}
