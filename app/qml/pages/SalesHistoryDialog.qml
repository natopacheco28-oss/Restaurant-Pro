import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Historial de ventas: tabla + detalle de renglones + reimpresión. */
DialogWindow {
    id: dialog
    preferredWidth: 820
    preferredHeight: 540
    standardButtons: C.Dialog.NoButton
    padding: 0

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            height: 52
            color: T.surface
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 18
                anchors.rightMargin: 12
                Text { text: "Historial de ventas"; font.pixelSize: 16; font.weight: Font.DemiBold; color: T.text }
                IconButton { iconName: "x"; onClicked: dialog.close() }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: T.border }
        }

        // ANCHORS (no RowLayout): la tabla de ventas quedaba con 2 px de
        // ancho porque el panel derecho se llevaba todo el espacio.
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 14
            Layout.rightMargin: 14
            Layout.topMargin: 14
            Layout.bottomMargin: 14

            DataTable {
                id: salesTable
                anchors {
                    left: parent.left; top: parent.top; bottom: parent.bottom
                    right: rightPanel.left; rightMargin: 14
                }
                model: Pos.history
                columns: [
                    { title: "Folio", role: "folio", w: 1, fmt: "int" },
                    { title: "Fecha", role: "datetime", w: 2.2 },
                    { title: "Cliente", role: "customer", w: 1.6 },
                    { title: "Mesero", role: "waiter", w: 1.2 },
                    { title: "Tipo", role: "order_type", w: 1.4 },
                    { title: "Método", role: "payment_method", w: 1.6 },
                    { title: "Total", role: "total", w: 1.4, fmt: "money", align: "right" }
                ]
                onRowClicked: function (index) {
                    var row = Pos.history.rows[index]
                    if (row) Pos.load_sale_items(row.id)
                }
            }

            ColumnLayout {
                id: rightPanel
                anchors {
                    right: parent.right; top: parent.top; bottom: parent.bottom
                }
                width: 260
                spacing: 8

                Text { text: "Renglones"; font.pixelSize: 13; font.weight: Font.DemiBold; color: T.text }
                DataTable {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: Pos.saleItems
                    columns: [
                        { title: "Producto", role: "product_name", w: 1.8 },
                        { title: "Modificadores", role: "modifiers_text", w: 2.2 },
                        { title: "Cant", role: "quantity", w: 1, fmt: "qty", align: "right" },
                        { title: "Importe", role: "line_total", w: 1.4, fmt: "money", align: "right" }
                    ]
                }
                AppButton {
                    Layout.alignment: Qt.AlignRight
                    variant: "secondary"
                    iconName: "printer"
                    text: "Reimprimir"
                    onClicked: {
                        var row = Pos.history.rows[salesTable.currentRow]
                        if (!row) { Bridge.notify("Historial", "Selecciona una venta", "warning"); return }
                        var r = Pos.reprint(row.id)
                        Bridge.notify("Reimpresión", r.message || "", r.ok ? "success" : "error")
                    }
                }
            }
        }
    }

    onOpened: {
        // Datos SIEMPRE frescos al abrir (la venta recién cobrada aparece)
        Pos.refresh_history()
        // Selecciona la venta más reciente para mostrar sus renglones
        if (Pos.history.count > 0) {
            salesTable.currentRow = 0
            var row = Pos.history.rows[0]
            if (row) Pos.load_sale_items(row.id)
        }
    }
}
