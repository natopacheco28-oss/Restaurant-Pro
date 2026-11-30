import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Modal de cobro: pago recibido, cliente (autocompletado con alta
   automática), mesero, nota e impresión. */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    property string totalText: ""
    property real discountAmount: 0
    property real tipAmount: 0
    property string paymentMethod: "efectivo"
    readonly property bool isCash: paymentMethod === "efectivo"
    readonly property real totalValue: _num(totalText)
    readonly property real paidValue: paidInput.text.length > 0 ? _num(paidInput.text) : 0
    readonly property string methodLabel: paymentMethod === "tarjeta" ? "Tarjeta"
                                        : paymentMethod === "transferencia" ? "Transferencia" : "Efectivo"
    property int selectedCustomerId: 0
    property int selectedCustomerPoints: 0

    function openDialog(total, discount, tip, method) {
        totalText = total
        discountAmount = discount
        tipAmount = tip
        paymentMethod = method || "efectivo"
        paidInput.text = ""
        clientField.clear()
        selectedCustomerId = 0
        selectedCustomerPoints = 0
        waiterInput.text = ""
        noteInput.text = ""
        printCheck.checked = true
        Clients.refresh()
        open()
        if (isCash) paidInput.forceActiveFocus()
    }

    function _num(text) {
        var cleaned = String(text).replace(/[^0-9.\-]/g, "")
        var v = parseFloat(cleaned)
        return isNaN(v) ? 0 : v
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

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 72
            radius: Theme.cardRadius
            color: T.selected
            border.width: 1
            border.color: Qt.rgba(0.145, 0.388, 0.921, 0.25)
            RowLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12
                Icon {
                    name: dialog.paymentMethod === "tarjeta" ? "credit-card"
                        : dialog.paymentMethod === "transferencia" ? "landmark" : "banknote"
                    size: 22
                    color: T.accent
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Text { text: "Total a cobrar"; font.pixelSize: Theme.fontSmall; color: T.textSec }
                    Text { text: "Pago con " + dialog.methodLabel.toLowerCase()
                           font.pixelSize: Theme.fontBody; font.weight: Font.Medium; color: T.text }
                }
                Text { text: dialog.totalText; font.pixelSize: 26; font.weight: Font.Bold; color: T.accent }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: dialog.isCash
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
            visible: dialog.isCash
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
                    variant: "secondary"
                    text: index === 0 ? "Exacto" : Bridge.money(modelData)
                    onClicked: paidInput.text = Number(modelData).toFixed(2)
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: dialog.isCash && paidInput.text.length > 0
            Text { text: dialog.paidValue + 1e-9 >= dialog.totalValue ? "Cambio" : "Faltan"
                   font.pixelSize: Theme.fontBody; color: T.textSec }
            Item { Layout.fillWidth: true }
            Text {
                text: Bridge.money(Math.abs(dialog.paidValue - dialog.totalValue))
                font.pixelSize: Theme.fontLarge
                font.weight: Font.Bold
                color: dialog.paidValue + 1e-9 >= dialog.totalValue ? T.success : T.danger
            }
        }

        // ── Cliente: registrado (autocompletado) o nuevo (alta automática
        //    al cobrar, aunque los puntos estén apagados) ──
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text {
                text: SettingsCtl.loyaltyEnabled
                      ? "Cliente (puntos de fidelidad)"
                      : "Cliente (se registra en automático)"
                font.pixelSize: 12; color: T.textSec
            }
            SuggestField {
                id: clientField
                objectName: "chargeClient"
                Layout.fillWidth: true
                placeholderText: "Ej. María… — registrado o nuevo"
                rows: dialog._clientRows()
                onPicked: function (row) {
                    dialog.selectedCustomerId = Number(row.id || 0)
                    dialog.selectedCustomerPoints = Number(row.points || 0)
                }
            }
            Text {
                Layout.fillWidth: true
                visible: dialog.selectedCustomerId > 0 && SettingsCtl.loyaltyEnabled
                text: clientField.text + " · " +
                      dialog.selectedCustomerPoints +
                      " pts · ganará ≈ " +
                      Math.floor(dialog._num(dialog.totalText) / 100) +
                      " pts con esta venta"
                font.pixelSize: 12
                color: T.success
                wrapMode: Text.WordWrap
            }
            Text {
                Layout.fillWidth: true
                visible: dialog.selectedCustomerId > 0 && !SettingsCtl.loyaltyEnabled
                text: clientField.text + " · cliente registrado"
                font.pixelSize: 12
                color: T.success
                wrapMode: Text.WordWrap
            }
            Text {
                Layout.fillWidth: true
                visible: dialog.selectedCustomerId === 0 &&
                         clientField.text.trim().length >= 2
                text: clientField.text.trim() +
                      " se registrará en automático al cobrar."
                font.pixelSize: 12
                color: T.textSec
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
                objectName: "chargeWaiter"
                Layout.fillWidth: true
                placeholderText: "Ej. Ana… (opcional)"
                rows: dialog._waiterRows()
            }
        }
        Field {
            id: noteInput
            objectName: "chargeNote"
            Layout.fillWidth: true
            placeholderOverride: "Nota de la venta (opcional)"
        }

        CheckBox {
            id: printCheck
            text: "Imprimir ticket (directo a impresora)"
            font.pixelSize: 12
            checked: true
        }

        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                objectName: "chargeConfirm"
                iconName: "check"
                text: "Cobrar ahora"
                enabled: !dialog.isCash || paidInput.text.length === 0
                         || dialog.paidValue + 1e-9 >= dialog.totalValue
                onClicked: dialog.accept()
            }
        }
    }

    onAccepted: {
        var r = Pos.checkout({
            discount: dialog.discountAmount,
            tip: dialog.tipAmount,
            payment_method: dialog.paymentMethod,
            paid: dialog.isCash && paidInput.text.length > 0 ? Number(paidInput.text) : null,
            customer: clientField.text.trim(),
            customer_id: clientField.pickedId,
            waiter: waiterField.text.trim(),
            note: noteInput.text,
            print_ticket: printCheck.checked
        })
        if (r.ok) {
            Bridge.notify("Venta cobrada", r.message || "", "success")
            if (r.loyalty && r.loyalty.earned > 0)
                Bridge.notify("Puntos de fidelidad",
                    r.loyalty.name + ": ganó " + r.loyalty.earned +
                    " pts · Balance: " + r.loyalty.balance + " pts", "success")
            else if (r.loyalty && (r.loyalty.created || !clientField.pickedId))
                Bridge.notify("Cliente registrado",
                    clientField.text.trim() +
                    " quedó registrado (puntos aún no activados)", "info")
            if (r.low_stock && r.low_stock.length > 0)
                Bridge.notify("Stock bajo", r.low_stock, "warning")
        } else {
            Bridge.notify("No se pudo cobrar", r.message || "", "error")
        }
    }
}
