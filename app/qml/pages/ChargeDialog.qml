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

    function openDialog(total, discount, tip) {
        totalText = total
        discountAmount = discount
        tipAmount = tip
        paidInput.text = ""
        customerInput.text = ""
        waiterInput.text = ""
        noteInput.text = ""
        printCheck.checked = true
        open()
        paidInput.forceActiveFocus()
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
            Field { id: customerInput; Layout.fillWidth: true; placeholderOverride: "Cliente (opcional)" }
            Field { id: waiterInput; Layout.fillWidth: true; placeholderOverride: "Mesero (opcional)" }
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
            waiter: waiterInput.text,
            note: noteInput.text,
            print_ticket: printCheck.checked
        })
        if (r.ok) {
            Bridge.notify("Venta cobrada", r.message || "", "success")
            if (r.low_stock && r.low_stock.length > 0)
                Bridge.notify("Stock bajo", r.low_stock, "warning")
        } else {
            Bridge.notify("No se pudo cobrar", r.message || "", "error")
        }
    }
}
