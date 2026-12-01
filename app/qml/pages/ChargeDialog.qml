import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Ventana «Cobrar» del punto de venta: cobra el ticket y CREA LA COMANDA
   con esos productos en un solo paso.
     Izquierda — Comanda: productos del ticket, tipo de pedido, mesa,
                 mesero, cliente (registrado o nuevo: alta automática),
                 nota para cocina y «Enviar a cocina».
     Derecha  — Pago: total, método, efectivo recibido/cambio e impresión.
   Primero se cobra; si el cobro falla no se envía nada a cocina. Las
   partidas agregadas con «Comanda (F2)» ya estaban en cocina y no se
   reenvían. */
DialogWindow {
    id: dialog
    objectName: "chargeDialog"
    title: "Cobrar y crear comanda"
    preferredWidth: 900
    standardButtons: C.Dialog.NoButton

    property string totalText: ""
    property real discountAmount: 0
    property real tipAmount: 0
    property string paymentMethod: "efectivo"
    property bool busy: false
    readonly property bool isCash: paymentMethod === "efectivo"
    readonly property real totalValue: _num(totalText)
    readonly property real paidValue: paidInput.text.length > 0 ? _num(paidInput.text) : 0
    readonly property int pendingKitchen: Pos.pendingKitchenCount
    readonly property bool isTable: Pos.orderType === "mesa"
    property int selectedCustomerPoints: 0

    function openDialog(total, discount, tip, method) {
        totalText = total
        discountAmount = discount
        tipAmount = tip
        paymentMethod = method || "efectivo"
        busy = false
        paidInput.text = ""
        clientField.clear()
        waiterField.clear()
        selectedCustomerPoints = 0
        noteInput.text = ""
        errorLabel.text = ""
        tableCombo.currentIndex = 0
        kitchenCheck.checked = true
        printCheck.checked = true
        Clients.refresh()
        open()
        clientField.forceFocus()
    }

    function _num(text) {
        var cleaned = String(text).replace(/[^0-9.\-]/g, "")
        var v = parseFloat(cleaned)
        return isNaN(v) ? 0 : v
    }

    function _qty(q) {
        var n = Number(q || 0)
        return n % 1 === 0 ? String(n) : n.toFixed(2)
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
                       + (SettingsCtl.loyaltyEnabled ? " — " + r.points + " pts" : ""),
                text: r.name,
                search: String(r.phone || ""),
                points: r.points
            })
        }
        return out
    }

    function _tableNames() {
        var out = ["Sin mesa"]
        var rws = Comandas.tables.rows
        for (var i = 0; i < rws.length; i++)
            if (Number(rws[i].active === undefined ? 1 : rws[i].active) === 1)
                out.push(String(rws[i].name))
        return out
    }

    function _submit() {
        if (busy) return
        errorLabel.text = ""
        if (isCash && paidInput.text.length > 0 && paidValue + 1e-9 < totalValue) {
            errorLabel.text = "El efectivo recibido es menor al total."
            return
        }
        busy = true
        var table = isTable && tableCombo.currentIndex > 0 ? tableCombo.currentText : ""
        var clientName = clientField.text.trim()
        var pickedClient = clientField.pickedId
        var r = Pos.checkout_with_comanda({
            discount: dialog.discountAmount,
            tip: dialog.tipAmount,
            payment_method: dialog.paymentMethod,
            paid: dialog.isCash && paidInput.text.length > 0 ? Number(paidInput.text) : null,
            customer: clientName,
            customer_id: pickedClient,
            waiter: waiterField.text.trim(),
            waiter_id: waiterField.pickedId,
            table: table,
            note: noteInput.text.trim(),
            send_kitchen: kitchenCheck.checked,
            print_ticket: printCheck.checked
        })
        busy = false
        if (!r.ok) {
            errorLabel.text = r.message || "No se pudo cobrar."
            return
        }
        dialog.close()
        Bridge.notify("Venta cobrada", r.message || "", "success")
        if (r.comanda_error)
            Bridge.notify("Cocina", "La venta quedó cobrada, pero la comanda no se " +
                          "pudo enviar: " + r.comanda_error, "warning")
        if (r.loyalty && r.loyalty.earned > 0)
            Bridge.notify("Puntos de fidelidad",
                r.loyalty.name + ": ganó " + r.loyalty.earned +
                " pts · Balance: " + r.loyalty.balance + " pts", "success")
        else if (clientName.length >= 2 && !pickedClient)
            Bridge.notify("Cliente registrado", clientName + " quedó registrado.", "info")
        if (r.low_stock && r.low_stock.length > 0)
            Bridge.notify("Stock bajo", r.low_stock, "warning")
    }

    RowLayout {
        width: parent.width
        spacing: 20

        // ===================== COMANDA =====================
        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: 10

            SubHeader { icon: "clipboard-list"; text: "Comanda" }

            // ---- productos del ticket ----
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(itemsList.contentHeight, 168) + 2
                radius: Theme.buttonRadius
                color: T.subtle
                border.width: 1
                border.color: T.border
                ListView {
                    id: itemsList
                    objectName: "chargeItems"
                    anchors.fill: parent
                    anchors.margins: 1
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    model: Pos.cart.rows
                    C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }
                    delegate: Item {
                        required property var modelData
                        required property int index
                        width: ListView.view.width
                        height: modelData.note ? 44 : 34
                        Rectangle {
                            visible: index > 0
                            anchors { left: parent.left; right: parent.right; top: parent.top
                                      leftMargin: 10; rightMargin: 10 }
                            height: 1
                            color: T.border
                        }
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 12
                            spacing: 8
                            Text {
                                text: dialog._qty(modelData.quantity) + "×"
                                font.pixelSize: Theme.fontBody
                                font.weight: Font.DemiBold
                                color: T.accent
                                Layout.preferredWidth: 34
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.name
                                    font.pixelSize: Theme.fontBody
                                    color: T.text
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    visible: !!modelData.note
                                    text: modelData.note || ""
                                    font.pixelSize: Theme.fontSmall
                                    color: T.textSec
                                    elide: Text.ElideRight
                                }
                            }
                            Badge {
                                visible: !!modelData.kitchen_sent
                                text: "Ya en cocina"
                                kind: "success"
                            }
                            Text {
                                text: Bridge.money(Number(modelData.line_total || 0))
                                font.pixelSize: Theme.fontBody
                                font.weight: Font.Medium
                                color: T.text
                            }
                        }
                    }
                }
            }

            // ---- tipo de pedido ----
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: Pos.orderTypes.rows
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool active: Pos.orderType === modelData.value
                        Layout.fillWidth: true
                        Layout.preferredHeight: 36
                        radius: Theme.buttonRadius
                        color: active ? T.selected : otMouse.containsMouse ? T.hover : T.surface
                        border.width: active ? 2 : 1
                        border.color: active ? T.accent : T.border
                        Text {
                            anchors.centerIn: parent
                            text: modelData.label
                            font.pixelSize: Theme.fontSmall + 0.5
                            font.weight: parent.active ? Font.DemiBold : Font.Medium
                            color: parent.active ? T.accent : T.text
                        }
                        MouseArea {
                            id: otMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: Pos.set_order_type(modelData.value)
                        }
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: modelData.label
                    }
                }
            }

            // ---- mesa + mesero ----
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                ColumnLayout {
                    visible: dialog.isTable
                    Layout.preferredWidth: 170
                    spacing: 4
                    Text { text: "Mesa"; font.pixelSize: 12; color: T.textSec }
                    Combo {
                        id: tableCombo
                        objectName: "chargeTable"
                        Layout.fillWidth: true
                        model: dialog._tableNames()
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text { text: "Mesero que atendió (elige o escribe)"; font.pixelSize: 12; color: T.textSec }
                    SuggestField {
                        id: waiterField
                        objectName: "chargeWaiter"
                        Layout.fillWidth: true
                        placeholderText: "Ej. Ana… (opcional)"
                        rows: dialog._waiterRows()
                    }
                }
            }

            // ---- cliente ----
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text {
                    text: SettingsCtl.loyaltyEnabled
                          ? "Cliente (elige registrado o escribe su nombre · puntos)"
                          : "Cliente (elige registrado o escribe su nombre)"
                    font.pixelSize: 12; color: T.textSec
                }
                SuggestField {
                    id: clientField
                    objectName: "chargeClient"
                    Layout.fillWidth: true
                    placeholderText: "Ej. María… — registrado o nuevo"
                    rows: dialog._clientRows()
                    onPicked: function (row) {
                        dialog.selectedCustomerPoints = Number(row.points || 0)
                    }
                }
                Text {
                    Layout.fillWidth: true
                    visible: clientField.pickedId > 0
                    text: clientField.text +
                          (SettingsCtl.loyaltyEnabled
                           ? " · " + dialog.selectedCustomerPoints + " pts · ganará ≈ " +
                             Math.floor(dialog.totalValue / 100) + " pts"
                           : " · cliente registrado")
                    font.pixelSize: 12
                    color: T.success
                    wrapMode: Text.WordWrap
                }
                Text {
                    Layout.fillWidth: true
                    visible: clientField.pickedId === 0 && clientField.text.trim().length >= 2
                    text: clientField.text.trim() + " se registrará en automático al cobrar."
                    font.pixelSize: 12
                    color: T.textSec
                    wrapMode: Text.WordWrap
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Nota para cocina y ticket"; font.pixelSize: 12; color: T.textSec }
                Field {
                    id: noteInput
                    objectName: "chargeNote"
                    Layout.fillWidth: true
                    placeholderOverride: "Ej. sin cebolla, salsa aparte (opcional)"
                }
            }

            CheckBox {
                id: kitchenCheck
                objectName: "chargeKitchen"
                enabled: dialog.pendingKitchen > 0
                checked: true
                font.pixelSize: 12
                text: dialog.pendingKitchen > 0
                      ? "Enviar comanda a cocina (" + dialog.pendingKitchen +
                        (dialog.pendingKitchen === 1 ? " producto)" : " productos)")
                      : "Todos los productos ya están en cocina"
            }
        }

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            color: T.border
        }

        // ===================== PAGO =====================
        ColumnLayout {
            Layout.preferredWidth: 320
            Layout.maximumWidth: 340
            Layout.fillHeight: true
            Layout.alignment: Qt.AlignTop
            spacing: 10

            SubHeader { icon: "wallet"; text: "Pago" }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 72
                radius: Theme.cardRadius
                color: T.selected
                border.width: 1
                border.color: Qt.rgba(0.145, 0.388, 0.921, 0.25)
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 0
                    Text { text: "Total a cobrar"; font.pixelSize: Theme.fontSmall; color: T.textSec }
                    Text {
                        objectName: "chargeTotal"
                        text: dialog.totalText
                        font.pixelSize: 26; font.weight: Font.Bold; color: T.accent
                    }
                }
            }

            // ---- método ----
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: Pos.paymentMethods.rows
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool active: dialog.paymentMethod === modelData.value
                        Layout.fillWidth: true
                        Layout.preferredHeight: 40
                        radius: Theme.buttonRadius
                        color: active ? T.selected : pmMouse.containsMouse ? T.hover : T.surface
                        border.width: active ? 2 : 1
                        border.color: active ? T.accent : T.border
                        Text {
                            anchors.centerIn: parent
                            text: modelData.label
                            font.pixelSize: Theme.fontSmall + 0.5
                            font.weight: parent.active ? Font.DemiBold : Font.Medium
                            color: parent.active ? T.accent : T.text
                        }
                        MouseArea {
                            id: pmMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: dialog.paymentMethod = modelData.value
                        }
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: modelData.label
                    }
                }
            }

            // ---- efectivo ----
            ColumnLayout {
                Layout.fillWidth: true
                visible: dialog.isCash
                spacing: 6
                Text { text: "Efectivo recibido"; font.pixelSize: 12; color: T.textSec }
                Field {
                    id: paidInput
                    objectName: "paidInput"
                    Layout.fillWidth: true
                    placeholderOverride: "Monto entregado (opcional)"
                    validator: DoubleValidator { bottom: 0; decimals: 2 }
                    onAccepted: dialog._submit()
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater {
                        model: {
                            var vals = [dialog.totalValue, 50, 100, 200, 500, 1000]
                            var out = []
                            for (var i = 0; i < vals.length; i++) {
                                var v = vals[i]
                                if (v > 0 && out.indexOf(v) < 0 && (i === 0 || v >= dialog.totalValue))
                                    out.push(v)
                            }
                            return out
                        }
                        delegate: AppButton {
                            required property var modelData
                            required property int index
                            variant: "secondary"
                            size: "small"
                            text: index === 0 ? "Exacto" : Bridge.money(modelData)
                            onClicked: paidInput.text = Number(modelData).toFixed(2)
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    visible: paidInput.text.length > 0
                    Text {
                        text: dialog.paidValue + 1e-9 >= dialog.totalValue ? "Cambio" : "Faltan"
                        font.pixelSize: Theme.fontBody; color: T.textSec
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        objectName: "chargeChange"
                        text: Bridge.money(Math.abs(dialog.paidValue - dialog.totalValue))
                        font.pixelSize: Theme.fontLarge
                        font.weight: Font.Bold
                        color: dialog.paidValue + 1e-9 >= dialog.totalValue ? T.success : T.danger
                    }
                }
            }

            CheckBox {
                id: printCheck
                text: "Imprimir ticket (directo a impresora)"
                font.pixelSize: 12
                checked: true
            }

            Item { Layout.fillHeight: true; Layout.minimumHeight: 4 }

            Text {
                id: errorLabel
                objectName: "chargeError"
                Layout.fillWidth: true
                visible: text.length > 0
                font.pixelSize: 12
                color: T.danger
                wrapMode: Text.WordWrap
            }

            AppButton {
                objectName: "chargeConfirm"
                Layout.fillWidth: true
                size: "large"
                iconName: "check"
                text: kitchenCheck.checked && dialog.pendingKitchen > 0
                      ? "Cobrar y enviar a cocina" : "Cobrar ahora"
                enabled: !dialog.busy && Pos.cart.count > 0
                         && (!dialog.isCash || paidInput.text.length === 0
                             || dialog.paidValue + 1e-9 >= dialog.totalValue)
                onClicked: dialog._submit()
            }
            AppButton {
                Layout.fillWidth: true
                variant: "secondary"
                text: "Cancelar"
                onClicked: dialog.reject()
            }
        }
    }

    component SubHeader: RowLayout {
        property string icon: ""
        property string text: ""
        spacing: 8
        Icon { name: parent.icon; size: 16; color: T.accent }
        Text {
            text: parent.text
            font.pixelSize: Theme.fontSubtitle
            font.weight: Font.DemiBold
            color: T.text
        }
    }
}
