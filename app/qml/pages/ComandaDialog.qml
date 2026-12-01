import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Comanda (F2) desde Ventas:
   - PRODUCTO: escribe y filtra el catálogo (coincidencias); si no existe
     se escribe manualmente con su precio.
   - CLIENTE: escribe su nombre — si está registrado aparece para elegirlo;
     si es nuevo SE REGISTRA EN AUTOMÁTICO al enviar.
   La partida se agrega al TICKET ACTUAL y al mismo tiempo se envía a
   COCINA (mismo canal que la APK de mesero). */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    property int selectedCustomerId: 0
    property int selectedCustomerPoints: 0

    function openDialog() {
        selectedCustomerId = 0
        selectedCustomerPoints = 0
        productField.clear()
        clientField.clear()
        waiterField.clear()
        qtyInput.text = "1"
        priceInput.text = ""
        noteInput.text = ""
        errorLabel.text = ""
        Catalog.refresh()
        Clients.refresh()
        open()
        productField.forceFocus()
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
            Text {
                text: "Producto del catálogo (escribe para filtrar)"
                font.pixelSize: 12; color: T.textSec
            }
            SuggestField {
                id: productField
                objectName: "comandaProduct"
                Layout.fillWidth: true
                placeholderText: "Ej. Tacos… o concepto libre"
                rows: dialog._productRows()
                onPicked: function (row) {
                    if (Number(row.price || 0) > 0)
                        priceInput.text = Number(row.price).toFixed(2)
                }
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
                    text: "Precio unitario (editable)"
                    font.pixelSize: 12; color: T.textSec
                }
                Field {
                    id: priceInput
                    objectName: "comandaPrice"
                    Layout.fillWidth: true
                    placeholderOverride: "0.00"
                    validator: DoubleValidator { bottom: 0; decimals: 2 }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text {
                text: "Cliente (elige registrado o escribe su nombre)"
                font.pixelSize: 12; color: T.textSec
            }
            SuggestField {
                id: clientField
                objectName: "comandaClient"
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

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text {
                text: "Mesero que atendió (elige o escribe)"
                font.pixelSize: 12; color: T.textSec
            }
            SuggestField {
                id: waiterField
                objectName: "comandaWaiter"
                Layout.fillWidth: true
                placeholderText: "Ej. Ana… (opcional)"
                rows: dialog._waiterRows()
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Nota para cocina"; font.pixelSize: 12; color: T.textSec }
            Field {
                id: noteInput
                objectName: "comandaNote"
                Layout.fillWidth: true
                placeholderOverride: "Ej. sin cebolla"
            }
        }

        Text {
            id: errorLabel
            objectName: "comandaError"
            Layout.fillWidth: true
            visible: text.length > 0
            font.pixelSize: 12
            color: T.danger
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton {
                variant: "secondary"
                text: "Cancelar"
                onClicked: dialog.reject()
            }
            AppButton {
                text: "Agregar y enviar a cocina"
                onClicked: {
                    errorLabel.text = ""
                    var qty = Number(qtyInput.text || 0)
                    if (!(qty > 0)) {
                        errorLabel.text = "La cantidad debe ser mayor a 0."
                        return
                    }
                    var name = productField.text.trim()
                    if (name.length === 0) {
                        errorLabel.text =
                            "Escribe el producto o elige uno del catálogo."
                        return
                    }
                    var price = Number(priceInput.text || 0)
                    if (productField.pickedRow && price <= 0)
                        price = Number(productField.pickedRow.price || 0)
                    if (price <= 0) {
                        errorLabel.text =
                            "El precio debe ser mayor a 0: elige el producto " +
                            "del catálogo (autocompleta el precio) o escríbelo."
                        return
                    }
                    var note = noteInput.text.trim()

                    // Cliente: elegido del autocompletado o ALTA AUTOMÁTICA
                    // por nombre (aunque los puntos estén apagados).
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

                    // 1) al ticket actual
                    var r1 = Pos.add_comanda(name, qty, price, note)
                    if (!r1.ok) {
                        errorLabel.text =
                            r1.message || "No se pudo agregar al ticket."
                        return
                    }
                    // 2) a cocina (mismo canal que la APK)
                    var r2 = Comandas.create_comanda({
                        waiter: waiterField.text.trim(),
                        waiter_id: waiterField.pickedId,
                        table: "",
                        note: note,
                        items: [{ name: name, qty: qty, note: note }],
                        customer_id: custId
                    })
                    Bridge.notify("Comanda enviada",
                        (r2.ok ? ("Cocina recibió la comanda " +
                                  (r2.folio ? ("#" + r2.folio) : ""))
                               : (r2.message || "Cocina no disponible")) +
                        " · " + name + " al ticket" +
                        (newClient ? " · cliente «" + custName +
                          "» registrado" : ""),
                        r2.ok ? "success" : "warning")
                    dialog.close()
                }
            }
        }
    }
}
