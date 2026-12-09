import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Punto de venta.
 *  - Izquierda: búsqueda, categorías en chips y cuadrícula de ProductCard
 *    (150–190 px de ancho, foto cover de 110 px, botón agregar de 32 px).
 *  - Derecha (siempre visible, 340–380 px): ticket con artículos, cantidad,
 *    precio unitario, subtotal, descuento, propina, impuesto, total, método
 *    de pago y botón de cobro.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    signal editPastaOptionsRequested()

    property string pageSearch: ""
    onPageSearchChanged: searchInput.text = pageSearch

    property var selectedCategory: "all"
    property string payMethod: "efectivo"

    // ---------- cálculo del ticket (idéntico al del servicio de ventas) ----------
    readonly property real subtotal: Number(Pos.totals.subtotal || 0)
    readonly property real discountValue: {
        var d = Number(discountInput.text || 0)
        if (isNaN(d) || d < 0) d = 0
        if (discountPct.checked) d = subtotal * Math.min(d, 100) / 100
        return Math.min(Math.round(d * 100) / 100, subtotal)
    }
    readonly property real tipValue: {
        var t = Number(tipInput.text || 0)
        if (isNaN(t) || t < 0) t = 0
        if (tipPct.checked) t = (subtotal - discountValue) * t / 100
        return Math.round(t * 100) / 100
    }
    readonly property real taxRate: Number(Pos.totals.tax_rate || 0)
    readonly property real taxValue: Math.round((subtotal - discountValue) * taxRate) / 100
    readonly property real totalValue: Math.max(0, subtotal - discountValue) + taxValue + tipValue

    // «Cobrar»: abre la ventana de cobro + comanda. Con la caja cerrada
    // se avisa y se abre «Abrir caja» (antes el botón quedaba inactivo).
    function openCharge() {
        if (Pos.cart.count === 0) return
        if (!Pos.hasCashSession) {
            Bridge.notify("Caja cerrada", "Abre la caja para poder cobrar.", "warning")
            cashDialog.open()
            return
        }
        chargeDialog.openDialog(totalLabel.text, page.discountValue,
                                page.tipValue, page.payMethod)
    }

    function methodIcon(v) {
        return v === "tarjeta" ? "credit-card" : v === "transferencia" ? "landmark" : "banknote"
    }

    // Los productos de la categoría Pastas abren su configurador propio.
    // Los productos normales conservan su agregado directo al carrito.
    function handleAdd(p) {
        if (Pos.product_is_pasta(p.id))
            pastaOrderDialog.openFor(p.id)
        else
            Pos.add_to_cart(p.id)
    }

    function editNote(row, current) {
        noteDialog.row = row
        noteField.text = current || ""
        noteDialog.open()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.sectionGap

        // ---------- encabezado ----------
        SectionHeader {
            Layout.fillWidth: true
            title: "Punto de venta"
            subtitle: Pos.sessionInfo
            AppButton {
                variant: "secondary"
                iconName: "history"
                text: "Historial"
                onClicked: salesHistoryDialog.open()
            }
            AppButton {
                variant: "secondary"
                iconName: "clipboard-list"
                text: "Comanda (F2)"
                onClicked: comandaDialog.openDialog()
            }
            AppButton {
                variant: Pos.hasCashSession ? "secondary" : "primary"
                iconName: Pos.hasCashSession ? "lock" : "lock-open"
                text: Pos.hasCashSession ? "Corte de caja (F4)" : "Abrir caja (F4)"
                onClicked: cashDialog.open()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Theme.cardGap

            // ================= izquierda: catálogo =================
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: Theme.cardRadius
                color: T.surface
                border.width: 1
                border.color: T.border

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.cardPadding
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        SearchField {
                            id: searchInput
                            objectName: "posSearch"
                            Layout.fillWidth: true
                            Layout.maximumWidth: 420
                            placeholderOverride: "Buscar producto por nombre…"
                            onTextChanged: searchTimer.restart()
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: grid.count + (grid.count === 1 ? " producto" : " productos")
                            font.pixelSize: Theme.fontSmall
                            color: T.textSec
                        }
                        Timer {
                            id: searchTimer
                            interval: 220
                            onTriggered: Pos.set_search(searchInput.text)
                        }
                    }

                    // chips de categoría (desplazables)
                    ListView {
                        id: chips
                        Layout.fillWidth: true
                        Layout.preferredHeight: 34
                        orientation: ListView.Horizontal
                        spacing: 8
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        model: {
                            var out = [{ label: "Todas", value: "all" }]
                            var rows = Pos.categories.rows
                            for (var i = 0; i < rows.length; i++)
                                out.push({ label: rows[i].name, value: rows[i].id })
                            return out
                        }
                        delegate: Rectangle {
                            readonly property bool active: String(page.selectedCategory) === String(modelData.value)
                            height: 34
                            width: chipText.implicitWidth + 28
                            radius: 17
                            color: active ? T.accent : chipMouse.containsMouse ? T.hover : T.surface
                            border.width: active ? 0 : 1
                            border.color: T.border
                            Behavior on color { ColorAnimation { duration: Theme.animFast } }
                            Text {
                                id: chipText
                                anchors.centerIn: parent
                                text: modelData.label
                                font.pixelSize: Theme.fontBody
                                font.weight: Font.Medium
                                color: parent.active ? T.white : T.text
                            }
                            MouseArea {
                                id: chipMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    page.selectedCategory = modelData.value
                                    Pos.set_category(modelData.value)
                                }
                            }
                        }
                    }

                    GridView {
                        id: grid
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        readonly property int cols: Math.max(1, Math.floor((width + 12) / (Theme.posCardMinWidth + 12)))
                        cellWidth: Math.floor(width / cols)
                        cellHeight: Theme.posCardHeight + 12
                        model: Pos.products
                        boundsBehavior: Flickable.StopAtBounds
                        C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }

                        delegate: Item {
                            width: grid.cellWidth
                            height: grid.cellHeight
                            ProductCard {
                                anchors { left: parent.left; top: parent.top }
                                width: Math.min(parent.width - 12, Theme.posCardMaxWidth + 40)
                                height: Theme.posCardHeight
                                name: model.name
                                category: model.category_name || ""
                                price: Bridge.money(model.price)
                                image: model.image || ""
                                available: !!model.available
                                onAddClicked: if (model.available) page.handleAdd(model)
                            }
                        }

                        EmptyState {
                            anchors.fill: parent
                            visible: grid.count === 0
                            iconName: searchInput.text.length > 0 ? "search-x" : "utensils"
                            title: searchInput.text.length > 0 ? "Sin resultados" : "Agrega productos al menú"
                            detail: searchInput.text.length > 0
                                    ? "Prueba con otro nombre o cambia de categoría."
                                    : "Crea tus productos en Catálogo › Productos."
                            actionText: searchInput.text.length > 0 ? "" : "Ir a Productos"
                            onActionClicked: Bridge.navigate("productos")
                        }
                    }
                }
            }

            // ================= derecha: ticket =================
            Rectangle {
                id: cartPanel
                Layout.preferredWidth: page.width >= 1500 ? 380 : (page.width >= 1150 ? Theme.posCartWidth : 340)
                Layout.fillHeight: true
                radius: Theme.cardRadius
                color: T.surface
                border.width: 1
                border.color: T.border

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.cardPadding
                    spacing: cartPanel.height < 560 ? 8 : 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text {
                            text: "Ticket actual"
                            font.pixelSize: Theme.fontSubtitle
                            font.weight: Font.DemiBold
                            color: T.text
                        }
                        StatusBadge {
                            visible: Pos.cart.count > 0
                            dot: false
                            kind: "info"
                            text: Number(Pos.totals.units || 0).toLocaleString(Qt.locale(), "f", 0) + " art."
                        }
                        Item { Layout.fillWidth: true }
                        IconButton {
                            iconName: "trash-2"
                            tip: "Vaciar ticket"
                            enabled: Pos.cart.count > 0
                            onClicked: Pos.clear_cart()
                        }
                    }

                    // tipo de pedido (segmentado)
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 36
                        radius: Theme.buttonRadius
                        color: T.subtle
                        border.width: 1
                        border.color: T.border
                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 3
                            spacing: 3
                            Repeater {
                                model: Pos.orderTypes.rows
                                delegate: Rectangle {
                                    readonly property bool active: Pos.orderType === modelData.value
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    radius: Theme.buttonRadius - 2
                                    color: active ? T.surface : otMouse.containsMouse ? T.hover : "transparent"
                                    border.width: active ? 1 : 0
                                    border.color: T.border
                                    Text {
                                        anchors.centerIn: parent
                                        width: parent.width - 8
                                        horizontalAlignment: Text.AlignHCenter
                                        elide: Text.ElideRight
                                        text: modelData.label
                                        font.pixelSize: Theme.fontSmall + 0.5
                                        font.weight: parent.active ? Font.DemiBold : Font.Medium
                                        color: parent.active ? T.accent : T.textSec
                                    }
                                    MouseArea {
                                        id: otMouse
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: Pos.set_order_type(modelData.value)
                                    }
                                }
                            }
                        }
                    }

                    // artículos
                    ListView {
                        id: cartList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 64
                        clip: true
                        spacing: 0
                        model: Pos.cart
                        boundsBehavior: Flickable.StopAtBounds
                        C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }

                        delegate: Item {
                            width: cartList.width
                            height: (model.modifiers_text && model.modifiers_text.length > 0) ? 88 : 64

                            Rectangle {
                                anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                                height: 1
                                color: T.border
                                visible: index < cartList.count - 1
                            }

                            RowLayout {
                                anchors.fill: parent
                                anchors.rightMargin: 4
                                spacing: 10

                                ProductThumbnail {
                                    Layout.preferredWidth: Theme.thumbTable
                                    Layout.preferredHeight: Theme.thumbTable
                                    source: model.image || ""
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    Text {
                                        Layout.fillWidth: true
                                        text: model.name
                                        font.pixelSize: Theme.fontBody
                                        font.weight: Font.DemiBold
                                        color: T.text
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        visible: model.modifiers_text && model.modifiers_text.length > 0
                                        text: model.modifiers_text || ""
                                        font.pixelSize: Theme.fontSmall
                                        color: T.accent
                                        wrapMode: Text.WordWrap
                                        maximumLineCount: 2
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: model.note && model.note.length > 0
                                              ? Bridge.money(model.unit_price) + " · " + model.note
                                              : Bridge.money(model.unit_price) + " c/u"
                                        font.pixelSize: Theme.fontSmall
                                        color: T.textSec
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        text: Bridge.money(model.line_total)
                                        font.pixelSize: Theme.fontBody
                                        font.weight: Font.Bold
                                        color: T.text
                                    }
                                }
                                // stepper − cantidad +
                                Rectangle {
                                    Layout.preferredWidth: 92
                                    Layout.preferredHeight: 30
                                    radius: Theme.buttonRadius
                                    border.width: 1
                                    border.color: T.border
                                    color: T.surface
                                    RowLayout {
                                        anchors.fill: parent
                                        spacing: 0
                                        IconButton {
                                            Layout.preferredWidth: 28
                                            Layout.preferredHeight: 28
                                            iconName: "minus"
                                            iconSize: 14
                                            tip: "Quitar uno"
                                            onClicked: Pos.change_quantity(index, -1)
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: Number(model.quantity).toLocaleString(Qt.locale(), "f", 0)
                                            font.pixelSize: Theme.fontBody
                                            font.weight: Font.DemiBold
                                            color: T.text
                                            horizontalAlignment: Text.AlignHCenter
                                        }
                                        IconButton {
                                            Layout.preferredWidth: 28
                                            Layout.preferredHeight: 28
                                            iconName: "plus"
                                            iconSize: 14
                                            tip: "Agregar uno"
                                            onClicked: Pos.change_quantity(index, 1)
                                        }
                                    }
                                }
                                IconButton {
                                    Layout.preferredWidth: 28
                                    Layout.preferredHeight: 28
                                    iconName: "message-square"
                                    iconSize: 14
                                    tip: "Comentario para cocina"
                                    onClicked: page.editNote(index, model.note || "")
                                }
                                IconButton {
                                    Layout.preferredWidth: 28
                                    Layout.preferredHeight: 28
                                    iconName: "x"
                                    iconSize: 14
                                    tip: "Quitar del ticket"
                                    onClicked: Pos.remove_row(index)
                                }
                            }
                        }

                        EmptyState {
                            anchors.fill: parent
                            visible: cartList.count === 0
                            iconName: "shopping-basket"
                            title: "Ticket vacío"
                            detail: "Toca un producto para agregarlo o crea una comanda (F2)."
                        }
                    }

                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: T.border }

                    // ---------- ajustes: descuento y propina ----------
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 3
                        columnSpacing: 8
                        rowSpacing: 8

                        Text { text: "Descuento"; font.pixelSize: Theme.fontSmall + 0.5; color: T.textSec
                               Layout.preferredWidth: 72 }
                        Field {
                            id: discountInput
                            objectName: "posDiscount"
                            Layout.fillWidth: true
                            implicitHeight: 34
                            placeholderOverride: "0"
                            validator: DoubleValidator { bottom: 0; decimals: 2 }
                        }
                        UnitToggle { id: discountPct }

                        Text { text: "Propina"; font.pixelSize: Theme.fontSmall + 0.5; color: T.textSec
                               Layout.preferredWidth: 72 }
                        Field {
                            id: tipInput
                            objectName: "posTip"
                            Layout.fillWidth: true
                            implicitHeight: 34
                            placeholderOverride: "0"
                            validator: DoubleValidator { bottom: 0; decimals: 2 }
                        }
                        UnitToggle { id: tipPct }
                    }

                    // ---------- totales ----------
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        SummaryLine { label: "Subtotal"; value: Bridge.money(page.subtotal) }
                        SummaryLine {
                            visible: page.discountValue > 0
                            label: "Descuento"; value: "− " + Bridge.money(page.discountValue)
                            valueColor: T.success
                        }
                        SummaryLine {
                            visible: page.taxRate > 0
                            label: "Impuesto (" + page.taxRate.toLocaleString(Qt.locale(), "f", page.taxRate % 1 ? 1 : 0) + " %)"
                            value: Bridge.money(page.taxValue)
                        }
                        SummaryLine {
                            visible: page.tipValue > 0
                            label: "Propina"; value: Bridge.money(page.tipValue)
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 4
                            Text { text: "Total"; font.pixelSize: Theme.fontLarge; font.weight: Font.Bold; color: T.text }
                            Item { Layout.fillWidth: true }
                            Text {
                                id: totalLabel
                                objectName: "posTotal"
                                text: Bridge.money(page.totalValue)
                                font.pixelSize: 24
                                font.weight: Font.Bold
                                color: T.text
                            }
                        }
                    }

                    // ---------- método de pago ----------
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Repeater {
                            model: Pos.paymentMethods.rows
                            delegate: Rectangle {
                                readonly property bool active: page.payMethod === modelData.value
                                Layout.fillWidth: true
                                Layout.preferredHeight: 44
                                radius: Theme.buttonRadius
                                color: active ? T.selected : pmMouse.containsMouse ? T.hover : T.surface
                                border.width: active ? 2 : 1
                                border.color: active ? T.accent : T.border
                                Behavior on color { ColorAnimation { duration: Theme.animFast } }
                                Row {
                                    anchors.centerIn: parent
                                    spacing: 6
                                    Icon {
                                        anchors.verticalCenter: parent.verticalCenter
                                        visible: cartPanel.width >= 360
                                        name: page.methodIcon(modelData.value)
                                        size: Theme.iconButton
                                        color: parent.parent.active ? T.accent : T.textSec
                                    }
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: modelData.label
                                        font.pixelSize: Theme.fontSmall + 0.5
                                        font.weight: parent.parent.active ? Font.DemiBold : Font.Medium
                                        color: parent.parent.active ? T.accent : T.text
                                    }
                                }
                                MouseArea {
                                    id: pmMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: page.payMethod = modelData.value
                                }
                                Accessible.role: Accessible.RadioButton
                                Accessible.name: modelData.label
                            }
                        }
                    }

                    AppButton {
                        objectName: "posCharge"
                        Layout.fillWidth: true
                        size: "large"
                        iconName: page.methodIcon(page.payMethod)
                        text: "Cobrar " + Bridge.money(page.totalValue)
                        enabled: Pos.cart.count > 0
                        onClicked: page.openCharge()
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        visible: Pos.cart.count > 0 && !Pos.hasCashSession
                        spacing: 6
                        Icon { name: "triangle-alert"; size: 14; color: T.warning }
                        Text {
                            Layout.fillWidth: true
                            text: "Abre la caja (F4) para poder cobrar."
                            font.pixelSize: Theme.fontSmall
                            color: T.warningText
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }
    }

    // ---------- piezas locales ----------
    component SummaryLine: RowLayout {
        property string label: ""
        property string value: ""
        property color valueColor: T.text
        Layout.fillWidth: true
        Text { text: parent.label; font.pixelSize: Theme.fontBody; color: T.textSec }
        Item { Layout.fillWidth: true }
        Text { text: parent.value; font.pixelSize: Theme.fontBody; font.weight: Font.Medium; color: parent.valueColor }
    }

    // Conmutador $ / % de 2 segmentos
    component UnitToggle: Rectangle {
        id: ut
        property bool checked: false
        Layout.preferredWidth: 72
        Layout.preferredHeight: 34
        radius: Theme.buttonRadius
        color: T.subtle
        border.width: 1
        border.color: T.border
        Row {
            anchors.fill: parent
            anchors.margins: 3
            spacing: 2
            Repeater {
                model: ["$", "%"]
                delegate: Rectangle {
                    readonly property bool active: (index === 1) === ut.checked
                    width: (ut.width - 8) / 2
                    height: ut.height - 6
                    radius: Theme.buttonRadius - 2
                    color: active ? T.surface : "transparent"
                    border.width: active ? 1 : 0
                    border.color: T.border
                    Text {
                        anchors.centerIn: parent
                        text: modelData
                        font.pixelSize: Theme.fontBody
                        font.weight: Font.DemiBold
                        color: parent.active ? T.accent : T.textSec
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: ut.checked = (index === 1)
                    }
                }
            }
        }
    }

    // Comentario rápido por partida (para cocina)
    DialogWindow {
        id: noteDialog
        property int row: -1
        property var quickNotes: ["Sin cebolla", "Sin picante", "Extra queso",
                                  "Salsa aparte", "Extra picante", "Para llevar"]

        function save() {
            if (row >= 0) Pos.set_note(row, noteField.text)
            close()
        }

        preferredWidth: 440
        standardButtons: C.Dialog.NoButton

        ColumnLayout {
            width: parent.width
            spacing: 10

            Text {
                text: "Comentario para cocina"
                font.pixelSize: Theme.fontSubtitle
                font.weight: Font.DemiBold
                color: T.text
            }
            Field {
                id: noteField
                Layout.fillWidth: true
                placeholderOverride: "Ej. sin cebolla, extra queso…"
                onAccepted: noteDialog.save()
            }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: noteDialog.quickNotes
                    delegate: Rectangle {
                        id: chip
                        required property string modelData
                        width: chipText.implicitWidth + 20
                        height: 26
                        radius: 13
                        color: chipMouse.containsMouse ? T.selected : T.subtle
                        border.width: 1
                        border.color: T.border
                        Text {
                            id: chipText
                            anchors.centerIn: parent
                            text: modelData
                            font.pixelSize: Theme.fontSmall
                            color: T.text
                        }
                        MouseArea {
                            id: chipMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                var cur = noteField.text.trim()
                                var parts = cur.length > 0 ? cur.split(",") : []
                                for (var i = 0; i < parts.length; i++)
                                    if (parts[i].trim().toLowerCase() === modelData.toLowerCase())
                                        return
                                parts.push(modelData)
                                noteField.text = parts.join(", ").replace(/^,\s*/, "")
                            }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                SecondaryButton { text: "Cancelar"; onClicked: noteDialog.close() }
                PrimaryButton { text: "Guardar"; iconName: "check"; onClicked: noteDialog.save() }
            }
        }
    }

    PastaOrderDialog {
        id: pastaOrderDialog
        onChargePastaRequested: page.openCharge()
        onEditOptionsRequested: page.editPastaOptionsRequested()
    }
    ChargeDialog { id: chargeDialog }
    ComandaDialog { id: comandaDialog }
    CashDialog { id: cashDialog }
    SalesHistoryDialog { id: salesHistoryDialog }

    Connections {
        target: Pos
        function onSaleCompleted() {
            discountInput.text = ""
            tipInput.text = ""
            page.payMethod = "efectivo"
        }
    }
}
