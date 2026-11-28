import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Historial de ventas: tabla + detalle de renglones + reimpresión. */
C.Dialog {
    id: dialog
    width: 820
    height: 540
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
                IconButton { glyph: "✕"; onClicked: dialog.close() }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: T.border }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 14
            spacing: 14

            DataTable {
                id: salesTable
                Layout.fillWidth: true
                Layout.fillHeight: true
                model: Pos.history_model
                columns: [
                    { title: "Folio", role: "folio", w: 1, fmt: "int" },
                    { title: "Fecha", role: "datetime", w: 2.2 },
                    { title: "Tipo", role: "order_type", w: 1.4 },
                    { title: "Método", role: "payment_method", w: 1.6 },
                    { title: "Total", role: "total", w: 1.4, fmt: "money", align: "right" }
                ]
                onRowClicked: function (index) {
                    var folio = Pos.history_model.rows[index] ? Pos.history_model.rows[index].id : null
                    if (folio !== null) Pos.load_sale_items(folio)
                }
            }

            ColumnLayout {
                Layout.preferredWidth: 260
                Layout.fillHeight: true
                spacing: 8

                Text { text: "Renglones"; font.pixelSize: 13; font.weight: Font.DemiBold; color: T.text }
                DataTable {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: Pos.sale_items_model
                    columns: [
                        { title: "Producto", role: "name", w: 2.4 },
                        { title: "Cant", role: "quantity", w: 1, fmt: "qty", align: "right" },
                        { title: "Importe", role: "line_total", w: 1.4, fmt: "money", align: "right" }
                    ]
                }
                AppButton {
                    Layout.alignment: Qt.AlignRight
                    variant: "ghost"
                    iconText: "🖨"
                    text: "Reimprimir"
                    onClicked: {
                        var folio = Pos.history_model.rows[salesTable.currentRow]
                                    ? Pos.history_model.rows[salesTable.currentRow].id : null
                        if (folio === null) { Bridge.notify("Historial", "Selecciona una venta", "warning"); return }
                        var r = Pos.reprint(folio)
                        Bridge.notify("Reimpresión", r.message || "", r.ok ? "success" : "error")
                    }
                }
            }
        }
    }
}
