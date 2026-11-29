import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/*
 * Punto de venta: cuadrícula de productos (búsqueda + categorías) a la
 * izquierda y ticket actual (carrito, descuento, propina, total, cobrar).
 */
C.Page {
    id: page
    padding: 16
    background: null

    property string pageSearch: ""
    onPageSearchChanged: searchInput.text = pageSearch

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        // ---------- encabezado ----------
        SectionHeader {
            Layout.fillWidth: true
            title: "Punto de venta"
            subtitle: Pos.sessionInfo
            AppButton {
                variant: "ghost"
                iconText: "🕘"
                text: "Historial"
                onClicked: salesHistoryDialog.open()
            }
            AppButton {
                variant: "ghost"
                iconText: "🧾"
                text: "Comanda  (F2)"
                onClicked: comandaDialog.openDialog()
            }
            AppButton {
                iconText: "💵"
                text: "Caja  (F4)"
                onClicked: cashDialog.open()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            // ---------- izquierda: productos ----------
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.maximumWidth: 860
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Field {
                        id: searchInput
                        Layout.fillWidth: true
                        placeholderOverride: "Buscar producto por nombre…  (F1)"
                        onTextChanged: searchTimer.restart()
                    }
                    Timer {
                        id: searchTimer
                        interval: 220
                        onTriggered: Pos.set_search(searchInput.text)
                    }
                    Combo {
                        id: categoryCombo
                        Layout.preferredWidth: 200
                        model: [{ label: "Todas las categorías", value: "all" }]
                            .concat(Pos.categories.rows)
                        textRole: "label"
                        onActivated: function (idx) {
                            var v = model[idx] ? model[idx].value : "all"
                            Pos.set_category(v)
                        }
                    }
                }

                GridView {
                    id: grid
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    cellWidth: Math.floor(width / Math.max(2, Math.floor(width / 168)))
                    cellHeight: 148
                    model: Pos.products
                    boundsBehavior: Flickable.StopAtBounds
                    C.ScrollBar.vertical: C.ScrollBar {}

                    delegate: Item {
                        width: grid.cellWidth - 10
                        height: grid.cellHeight - 10

                        Rectangle {
                            id: card
                            anchors.fill: parent
                            radius: 8
                            color: T.surface
                            border.width: 1
                            border.color: mouseCard.containsMouse ? T.accent : T.border
                            opacity: model.available ? 1 : 0.55
                            Behavior on border.color { ColorAnimation { duration: 120 } }

                            // miniatura
                            Rectangle {
                                id: thumbArea
                                anchors { top: parent.top; left: parent.left; right: parent.right }
                                height: 62
                                color: T.rowAlt
                                radius: 8

                                Image {
                                    id: thumb
                                    anchors.fill: parent
                                    source: model.image && model.image.length > 0
                                            ? Bridge.file_url(model.image) : ""
                                    fillMode: Image.PreserveAspectCrop
                                    visible: status === Image.Ready
                                    asynchronous: true
                                }
                                Text {
                                    visible: !thumb.visible
                                    anchors.centerIn: parent
                                    text: "🍴"
                                    font.pixelSize: 22
                                    color: T.textSec
                                }
                            }

                            ColumnLayout {
                                anchors { top: thumbArea.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
                                anchors.margins: 8
                                spacing: 3

                                Text {
                                    Layout.fillWidth: true
                                    text: model.name
                                    font.pixelSize: 13
                                    font.weight: Font.DemiBold
                                    color: T.text
                                    elide: Text.ElideRight
                                    maximumLineCount: 2
                                    wrapMode: Text.Wrap
                                    Layout.preferredHeight: font.pixelSize * 1.25 * 2
                                }
                                Item { Layout.fillHeight: true }
                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        text: Bridge.money(model.price)
                                        font.pixelSize: 14
                                        font.weight: Font.Bold
                                        color: T.accent
                                    }
                                    Text {
                                        visible: model.category_name && model.category_name.length > 0
                                        text: model.category_name
                                        font.pixelSize: 10
                                        color: T.textSec
                                        elide: Text.ElideRight
                                        Layout.maximumWidth: 90
                                    }
                                }
                            }

                            MouseArea {
                                id: mouseCard
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: Pos.add_to_cart(model.id)
                            }
                        }
                    }

                    EmptyState {
                        anchors.centerIn: parent
                        visible: grid.count === 0
                        glyph: "🍽"
                        title: searchInput.text.length > 0 ? "Sin resultados"
                             : "Agrega productos al catálogo"
                        detail: searchInput.text.length > 0
                                ? "Prueba con otro nombre o cambia de categoría."
                                : "Ve a Catálogo para crear tu menú."
                    }
                }
            }

            // ---------- derecha: ticket ----------
            Rectangle {
                Layout.preferredWidth: 360
                Layout.fillHeight: true
                radius: 8
                color: T.surface
                border.width: 1
                border.color: T.border

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "Ticket actual"
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                            color: T.text
                        }
                        IconButton {
                            glyph: "🗑"
                            tip: "Vaciar ticket"
                            onClicked: Pos.clear_cart()
                        }
                    }

                    Combo {
                        id: orderTypeCombo
                        Layout.fillWidth: true
                        model: Pos.orderTypes.rows
                        textRole: "label"
                        onCurrentIndexChanged: {
                            if (currentIndex >= 0 && model[currentIndex])
                                Pos.set_order_type(model[currentIndex].value)
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

                    ListView {
                        id: cartList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 4
                        model: Pos.cart
                        boundsBehavior: Flickable.StopAtBounds
                        C.ScrollBar.vertical: C.ScrollBar {}

                        delegate: Rectangle {
                            width: cartList.width
                            height: cartColumn.implicitHeight + 10
                            radius: 6
                            color: T.rowAlt

                            ColumnLayout {
                                id: cartColumn
                                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 6 }
                                spacing: 2

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Text {
                                        Layout.fillWidth: true
                                        text: model.name
                                        font.pixelSize: 13
                                        font.weight: Font.DemiBold
                                        color: T.text
                                        elide: Text.ElideRight
                                    }
                                    IconButton {
                                        width: 24; height: 24
                                        glyph: "✕"
                                        glyphColor: T.textSec
                                        tip: "Quitar"
                                        onClicked: Pos.remove_row(index)
                                    }
                                }
                                Text {
                                    visible: model.note !== undefined && model.note.length > 0
                                    text: "↳ " + model.note
                                    font.pixelSize: 11
                                    color: T.textSec
                                    Layout.fillWidth: true
                                    elide: Text.ElideRight
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    // stepper − / +
                                    Row {
                                        spacing: 2
                                        IconButton {
                                            width: 24; height: 24
                                            glyph: "−"
                                            tip: "Menos"
                                            onClicked: Pos.change_quantity(index, -1)
                                        }
                                        Text {
                                            text: Number(model.quantity).toLocaleString(Qt.locale(), "f", 0)
                                            font.pixelSize: 13
                                            font.weight: Font.DemiBold
                                            color: T.text
                                            width: 30
                                            horizontalAlignment: Text.AlignHCenter
                                            anchors.verticalCenter: parent.verticalCenter
                                        }
                                        IconButton {
                                            width: 24; height: 24
                                            glyph: "+"
                                            tip: "Más"
                                            onClicked: Pos.change_quantity(index, 1)
                                        }
                                    }
                                    Text {
                                        text: Bridge.money(model.line_total)
                                        font.pixelSize: 13
                                        font.weight: Font.Bold
                                        color: T.text
                                    }
                                }
                            }
                        }

                        EmptyState {
                            anchors.centerIn: parent
                            visible: cartList.count === 0
                            glyph: "🧺"
                            title: "Ticket vacío"
                            detail: "Toca un producto o crea una comanda (F2)."
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

                    // ---------- totales ----------
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2
                        columnSpacing: 8
                        rowSpacing: 6

                        Text { text: "Subtotal"; font.pixelSize: 12; color: T.textSec }
                        Text {
                            text: Bridge.money(Pos.totals.subtotal)
                            font.pixelSize: 12; color: T.text
                            horizontalAlignment: Text.AlignRight
                            Layout.fillWidth: true
                        }

                        Text { text: "Descuento"; font.pixelSize: 12; color: T.textSec }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Field {
                                id: discountInput
                                Layout.preferredWidth: 74
                                placeholderOverride: "0"
                                validator: DoubleValidator { bottom: 0; decimals: 2 }
                            }
                            Combo {
                                id: discountType
                                Layout.preferredWidth: 56
                                model: ["$", "%"]
                            }
                        }

                        Text { text: "Propina"; font.pixelSize: 12; color: T.textSec }
                        Field {
                            id: tipInput
                            Layout.preferredWidth: 134
                            placeholderOverride: "0"
                            validator: DoubleValidator { bottom: 0; decimals: 2 }
                        }

                        Text { text: "Total"; font.pixelSize: 17; font.weight: Font.Bold; color: T.text }
                        Text {
                            id: totalLabel
                            text: {
                                var d = Number(discountInput.text || 0)
                                if (discountType.currentText === "%")
                                    d = Pos.totals.subtotal * d / 100
                                var t = Math.max(0, Pos.totals.subtotal - d)
                                    + Number(tipInput.text || 0)
                                return Bridge.money(t)
                            }
                            font.pixelSize: 21
                            font.weight: Font.Bold
                            color: T.accent
                            horizontalAlignment: Text.AlignRight
                            Layout.fillWidth: true
                        }
                    }

                    AppButton {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 40
                        text: "Cobrar"
                        iconText: "💳"
                        enabled: Pos.cart.count > 0 && Pos.hasCashSession
                        onClicked: {
                            var d = Number(discountInput.text || 0)
                            if (discountType.currentText === "%")
                                d = Pos.totals.subtotal * d / 100
                            chargeDialog.openDialog(totalLabel.text, d,
                                                    Number(tipInput.text || 0))
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        visible: Pos.cart.count > 0 && !Pos.hasCashSession
                        text: "Abre la caja (F4) para poder cobrar."
                        font.pixelSize: 11
                        color: T.warning
                        horizontalAlignment: Text.AlignHCenter
                    }
                }
            }
        }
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
        }
    }
}
