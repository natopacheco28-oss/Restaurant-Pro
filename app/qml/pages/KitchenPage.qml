import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Cocina: comandas de los meseros que llegan por la red (APK Android).
   Flujo: pendiente → en preparación → lista → entregada. */
Item {
    id: page
    property int innerTab: 0

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        SectionHeader {
            Layout.fillWidth: true
            title: "Cocina"
            subtitle: Comandas.pendingCount + " pendientes · " +
                      Comandas.preparingCount + " en preparación · " +
                      Comandas.readyCount + " listas"
            Text { text: "Mesa:"; Layout.alignment: Qt.AlignVCenter
                   font.pixelSize: 12; color: T.textSec }
            Combo {
                id: tableFilter
                Layout.preferredWidth: 150
                Layout.alignment: Qt.AlignVCenter
                model: ["Todas"].concat(
                    Comandas.tables.rows.map(function (t) { return t.name }))
                onActivated: function (idx) {
                    Comandas.set_table_filter(idx === 0 ? "" :
                                              Comandas.tables.rows[idx - 1].name)
                }
            }
            AppButton {
                variant: "ghost"
                iconText: "🔄"
                text: "Actualizar"
                onClicked: Comandas.refresh()
            }
            AppButton {
                variant: "ghost"
                iconText: "➕"
                text: "Comanda manual"
                onClicked: manualDialog.open()
            }
        }

        // ---------- tarjetas de comandas activas ----------
        ListView {
            id: comandaList
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: Comandas.open_comandas
            spacing: 10
            clip: true

            delegate: Rectangle {
                width: comandaList.width
                height: card.implicitHeight + 18
                radius: 8
                color: T.surface
                border.width: 1
                border.color: model.status === "lista" ? T.success : T.border

                RowLayout {
                    id: card
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 14

                    Rectangle {
                        Layout.preferredWidth: 62
                        Layout.fillHeight: true
                        radius: 6
                        color: model.status === "lista" ? T.success
                             : model.status === "en_preparacion" ? T.warning
                             : T.accent
                        Column {
                            anchors.centerIn: parent
                            spacing: 2
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: "#" + model.folio
                                font.pixelSize: 15; font.weight: Font.Bold
                                color: "#FFFFFF"
                            }
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: model.status === "lista" ? "LISTA"
                                     : model.status === "en_preparacion" ? "PREPARANDO"
                                     : "NUEVA"
                                font.pixelSize: 9; color: "#FFFFFF"; opacity: 0.9
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 4
                        RowLayout {
                            spacing: 10
                            Text { text: model.table_name || "Sin mesa"
                                   font.pixelSize: 14; font.weight: Font.DemiBold; color: T.text }
                            Text { text: "Mesero: " + (model.waiter || "—")
                                   font.pixelSize: 12; color: T.textSec }
                            Text {
                                visible: (model.customer_name || "").length > 0
                                text: "👤 " + model.customer_name +
                                      " (" + (model.customer_points || 0) + " pts)"
                                font.pixelSize: 12; color: T.success
                            }
                            Text { text: model.created_at || ""
                                   font.pixelSize: 11; color: T.textSec }
                        }
                        Text {
                            Layout.fillWidth: true
                            text: model.items_text
                            font.pixelSize: 13
                            color: T.text
                            wrapMode: Text.WordWrap
                        }
                        Text {
                            visible: (model.note || "").length > 0
                            text: "Nota: " + model.note
                            font.pixelSize: 12; color: T.textSec
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                        }
                    }

                    ColumnLayout {
                        Layout.alignment: Qt.AlignTop
                        spacing: 6
                        AppButton {
                            visible: model.status === "pendiente"
                            iconText: "👨‍🍳"
                            text: "Preparar"
                            onClicked: Comandas.set_status(model.id, "en_preparacion")
                        }
                        AppButton {
                            visible: model.status === "en_preparacion"
                            iconText: "🔔"
                            text: "Marcar lista"
                            onClicked: Comandas.set_status(model.id, "lista")
                        }
                        AppButton {
                            visible: model.status === "lista"
                            iconText: "✅"
                            text: "Entregada"
                            onClicked: Comandas.set_status(model.id, "entregada")
                        }
                        AppButton {
                            variant: "ghost"
                            iconText: "✕"
                            text: "Cancelar"
                            enabled: model.status !== "entregada"
                                     && model.status !== "cancelada"
                            onClicked: Comandas.set_status(model.id, "cancelada")
                        }
                    }
                }
            }
        }
    }

    EmptyState {
        anchors.centerIn: parent
        visible: Comandas.open_comandas.count === 0
        width: Math.min(420, page.width - 80)
        glyph: "🍳"
        title: "Sin comandas activas"
        detail: "Las comandas de los meseros (APK Android) aparecen aquí " +
                "en cuanto se envían por la red. Puedes probar con " +
                "«Comanda manual»."
    }

    ManualComandaDialog { id: manualDialog }
}
