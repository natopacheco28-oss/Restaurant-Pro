import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Modal de cobro: pago recibido, cliente, mesero, nota e impresión. */
C.Dialog {
    id: dialog
    width: 440
    standardButtons: C.Dialog.NoButton

    property string totalText: ""
    property real discountAmount: 0
    property real tipAmount: 0

    property int selectedCustomerId: 0
    property int selectedCustomerPoints: 0

    function openDialog(total, discount, tip) {
        totalText = total
        discountAmount = discount
        tipAmount = tip
        paidInput.text = ""
        customerInput.text = ""
        waiterInput.text = ""
        noteInput.text = ""
        selectedCustomerId = 0
        selectedCustomerPoints = 0
        clientCombo.currentIndex = -1
        newClientName.text = ""
        newClientPhone.text = ""
        newClientArea.visible = false
        printCheck.checked = true
        Clients.refresh()
        open()
        paidInput.forceActiveFocus()
    }

    function _pickClient() {
        var c = Clients.customer_at(clientCombo.currentIndex)
        selectedCustomerId = c.id || 0
        selectedCustomerPoints = c.points || 0
        customerInput.text = c.id ? c.name : ""
    }

    function _num(text) {
        var cleaned = String(text).replace(/[^0-9.\-]/g, "")
        var v = parseFloat(cleaned)
        return isNaN(v) ? 0 : v
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            Text { text: "Total a cobrar"; font.pixelSize: 13; color: T.textSec }
            Text { text: dialog.totalText; font.pixelSize: 24; font.weight: Font.Bold; color: T.accent }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text { text: "Recibido"; font.pixelSize: 12; color: T.textSec }
            Field {
                id: paidInput
                objectName: "paidInput"
                Layout.fillWidth: true
                placeholderOverride: "Monto entregado por el cliente"
                validator: DoubleValidator { bottom: 0; decimals: 2 }
            }
        }

        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: {
                    var vals = [dialog._num(dialog.totalText), 50, 100, 200, 500, 1000]
                    var out = []
                    for (var i = 0; i < vals.length; i++) {
                        var v = vals[i]
                        if (v > 0 && out.indexOf(v) < 0) out.push(v)
                    }
                    return out
                }
                delegate: AppButton {
                    variant: "ghost"
                    text: index === 0 ? "Exacto" : Bridge.money(modelData)
                    onClicked: paidInput.text = Number(modelData).toFixed(2)
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Field { id: customerInput; objectName: "chargeCustomer"; Layout.fillWidth: true; placeholderOverride: "Cliente (opcional)" }
            Field { id: waiterInput; Layout.fillWidth: true; placeholderOverride: "Mesero (opcional)" }
        }

        // ===== Cliente (registro SIEMPRE; puntos solo con loyalty on) =====
        ColumnLayout {
            Layout.fillWidth: true
            visible: true
            spacing: 6

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text {
                    text: SettingsCtl.loyaltyEnabled
                          ? "Cliente (puntos de fidelidad)"
                          : "Cliente (se registra en automático)"
                    font.pixelSize: 12; color: T.textSec
                }
                Combo {
                    id: clientCombo
                    objectName: "clientCombo"
                    Layout.fillWidth: true
                    model: Clients.customers
                    textRole: "label"
                    placeholderText: "Sin cliente"
                    onActivated: dialog._pickClient()
                }
            }
            Text {
                Layout.fillWidth: true
                visible: dialog.selectedCustomerId > 0 && SettingsCtl.loyaltyEnabled
                text: "👤 " + Clients.customer_at(clientCombo.currentIndex).name +
                      " · " + dialog.selectedCustomerPoints + " pts · ganará ≈ " +
                      Math.floor(dialog._num(dialog.totalText) / 100) + " pts con esta venta"
                font.pixelSize: 12
                color: T.success
                wrapMode: Text.WordWrap
            }
            Text {
                Layout.fillWidth: true
                visible: dialog.selectedCustomerId > 0 && !SettingsCtl.loyaltyEnabled
                text: "👤 " + Clients.customer_at(clientCombo.currentIndex).name +
                      " · cliente registrado (puntos desactivados en Ajustes → Seguridad)"
                font.pixelSize: 12
                color: T.textSec
                wrapMode: Text.WordWrap
            }
            RowLayout {
                Layout.fillWidth: true
                AppButton {
                    id: newClientBtn
                    variant: "ghost"
                    text: newClientArea.visible ? "Cancelar registro" : "＋ Registrar cliente nuevo"
                    onClicked: {
                        newClientArea.visible = !newClientArea.visible
                        if (newClientArea.visible) newClientName.forceActiveFocus()
                    }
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
                    placeholderOverride: "Nombre del cliente"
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
        }

        Field { id: noteInput; Layout.fillWidth: true; placeholderOverride: "Nota de la venta (opcional)" }

        C.CheckBox {
            id: printCheck
            text: "Imprimir ticket (directo a impresora)"
            font.pixelSize: 12
            checked: true
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "ghost"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton { text: "Cobrar ahora"; onClicked: dialog.accept() }
        }
    }

    onAccepted: {
        var r = Pos.checkout({
            discount: dialog.discountAmount,
            tip: dialog.tipAmount,
            paid: paidInput.text.length > 0 ? Number(paidInput.text) : null,
            customer: customerInput.text,
            customer_id: dialog.selectedCustomerId,
            waiter: waiterInput.text,
            note: noteInput.text,
            print_ticket: printCheck.checked
        })
        if (r.ok) {
            Bridge.notify("Venta cobrada", r.message || "", "success")
            if (r.loyalty && r.loyalty.earned > 0)
                Bridge.notify("Puntos de fidelidad",
                    r.loyalty.name + ": ganó " + r.loyalty.earned +
                    " pts · Balance: " + r.loyalty.balance + " pts", "success")
            else if (r.loyalty && r.loyalty.created)
                Bridge.notify("Cliente registrado",
                    r.loyalty.name + " quedó registrado (puntos aún no activados)",
                    "info")
            if (r.low_stock && r.low_stock.length > 0)
                Bridge.notify("Stock bajo", r.low_stock, "warning")
        } else {
            Bridge.notify("No se pudo cobrar", r.message || "", "error")
        }
    }
}
