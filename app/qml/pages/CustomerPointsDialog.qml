import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Puntos de fidelidad de un cliente: saldo, historial (kardex) y ajuste manual. */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    property int customerId: 0
    property string customerName: ""

    function openFor(id, name, points) {
        dialog.customerId = id || 0
        dialog.customerName = name || ""
        loadHistory()
        open()
    }

    function loadHistory() {
        historyModel.clear()
        var rows = Clients.points_history(dialog.customerId)
        for (var i = 0; i < rows.length; i++)
            historyModel.append(rows[i])
        var pts = currentPoints()
        pointsValue.text = pts + " puntos"
        pointsMoney.text = "Valen " + Clients.points_money(parseInt(pts) || 0) +
                           "  ·  1 punto = " + Clients.points_money(1)
    }

    function currentPoints() {
        var c = Clients.get_customer(dialog.customerId)
        return c.ok ? c.points : "0"
    }

    function adjust(delta) {
        var q = parseInt(adjustQty.text || "0")
        if (!q || q <= 0) {
            Bridge.notify("Puntos", "Escribe una cantidad mayor a 0.", "warning")
            return
        }
        var r = Clients.adjust_points(dialog.customerId,
                                     delta > 0 ? q : -q,
                                     adjustReason.text.trim() || "Ajuste manual")
        Bridge.notify("Puntos", r.message || "", r.ok ? "success" : "error")
        if (r.ok) {
            loadHistory()
            adjustQty.text = ""
            adjustReason.text = ""
        }
    }

    ColumnLayout {
        width: parent.width
        spacing: 12

        Text {
            text: "Puntos de fidelidad — " + dialog.customerName
            font.pixelSize: 15
            font.weight: Font.DemiBold
            color: T.text
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Card {
                Layout.fillWidth: true
                title: "Saldo actual"
                Column {
                    spacing: 4
                    Text {
                        id: pointsValue
                        text: "0 puntos"
                        font.pixelSize: 18
                        font.weight: Font.Bold
                        color: T.accent
                    }
                    Text {
                        id: pointsMoney
                        objectName: "pointsMoney"
                        text: ""
                        font.pixelSize: 12
                        color: T.textSec
                    }
                }
            }
        }

        SectionHeader {
            Layout.fillWidth: true
            title: "Historial de puntos"
            subtitle: historyModel.count + " movimientos"
        }

        ListView {
            id: historyList
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(historyModel.count * 40 + 40, 220)
            clip: true
            spacing: 0
            boundsBehavior: Flickable.StopAtBounds
            C.ScrollBar.vertical: C.ScrollBar { }
            model: historyModel
            header: Rectangle {
                width: historyList.width
                height: 32
                color: T.bg
                Row {
                    anchors.fill: parent
                    Text { width: parent.width * 0.30; text: "Fecha"; font.pixelSize: 11; font.weight: Font.DemiBold; color: T.textSec; leftPadding: 8 }
                    Text { width: parent.width * 0.18; text: "Δ"; font.pixelSize: 11; font.weight: Font.DemiBold; color: T.textSec }
                    Text { width: parent.width * 0.18; text: "Saldo"; font.pixelSize: 11; font.weight: Font.DemiBold; color: T.textSec }
                    Text { width: parent.width * 0.34; text: "Concepto"; font.pixelSize: 11; font.weight: Font.DemiBold; color: T.textSec }
                }
                Rectangle { width: parent.width; height: 1; color: T.border; anchors.bottom: parent.bottom }
            }
            delegate: Rectangle {
                width: historyList.width
                height: 40
                color: index % 2 === 1 ? T.rowAlt : "transparent"
                Row {
                    anchors.fill: parent
                    Text { width: parent.width * 0.30; text: String(model.created_at || "").replace("T", " ").slice(0, 16); font.pixelSize: 12; color: T.text; leftPadding: 8; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                    Text { width: parent.width * 0.18; text: (model.delta >= 0 ? "+" : "") + model.delta; font.pixelSize: 12; color: model.delta >= 0 ? T.success : T.danger; verticalAlignment: Text.AlignVCenter }
                    Text { width: parent.width * 0.18; text: String(model.balance); font.pixelSize: 12; color: T.text; verticalAlignment: Text.AlignVCenter }
                    Text { width: parent.width * 0.34; text: (model.concept || "") + (model.sale_folio ? " (#" + model.sale_folio + ")" : ""); font.pixelSize: 12; color: T.textSec; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                }
                Rectangle { width: parent.width; height: 1; color: T.border; anchors.bottom: parent.bottom; opacity: 0.4 }
            }
            EmptyState {
                anchors.centerIn: parent
                visible: historyModel.count === 0
                iconName: "star"
                title: "Sin movimientos"
                detail: "Aún no ha ganado ni perdido puntos."
            }
        }

        Rectangle {
            Layout.fillWidth: true
            height: 1
            color: T.border
        }

        SectionHeader {
            Layout.fillWidth: true
            title: "Ajustar puntos (manual)"
            subtitle: "Suma o resta puntos al saldo"
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Field {
                id: adjustQty
                Layout.preferredWidth: 90
                placeholderOverride: "Cantidad"
                validator: IntValidator { bottom: 1; top: 999999 }
            }
            Field {
                id: adjustReason
                Layout.fillWidth: true
                placeholderOverride: "Motivo (opcional)"
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            AppButton {
                variant: "secondary"
                text: "Añadir puntos"
                onClicked: adjust(1)
            }
            AppButton {
                variant: "secondary"
                text: "Quitar puntos"
                onClicked: adjust(-1)
            }
            Item { Layout.fillWidth: true }
            AppButton { text: "Cerrar"; onClicked: dialog.close() }
        }
    }

    ListModel { id: historyModel }
}
