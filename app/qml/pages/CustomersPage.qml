import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Clientes: alta, edición, baja y puntos de fidelidad (1 punto por $100 = $1).
   Los clientes se registran en automático al vender; aquí se administran
   manualmente y se consulta/ajusta su saldo de puntos. */
C.Page {
    id: page
    padding: 16
    background: null

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        SectionHeader {
            Layout.fillWidth: true
            title: "Clientes"
            subtitle: Clients.customers.count + " clientes" +
                      (Clients.enabled ? " · puntos de fidelidad activos"
                                       : " · puntos apagados (Ajustes → Seguridad)")
            AppButton {
                iconText: "＋"
                text: "Nuevo cliente"
                onClicked: window.requireUnlock("nuevoCliente")
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            Card {
                title: "Clientes registrados"
                Layout.fillWidth: true
                Layout.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Field {
                            id: searchInput
                            Layout.preferredWidth: 280
                            placeholderOverride: "Buscar cliente (nombre o teléfono)…"
                            onTextChanged: searchTimer.restart()
                        }
                        Timer {
                            id: searchTimer
                            interval: 220
                            onTriggered: Clients.refresh(searchInput.text)
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: "Doble clic para ver puntos · requiere desbloquear para editar"
                            font.pixelSize: 11
                            color: T.textSec
                            visible: !Security.unlocked
                        }
                    }

                    DataTable {
                        id: customersTable
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Clients.customers
                        columns: [
                            { title: "Nombre", role: "name", w: 2.4 },
                            { title: "Teléfono", role: "phone", w: 1.6 },
                            { title: "Puntos", role: "points", w: 0.9, fmt: "int", align: "right" },
                            { title: "Visitas", role: "visits", w: 0.9, fmt: "int", align: "right" },
                            { title: "Activo", role: "active", w: 1.0, type: "badge", align: "center" },
                            { title: "", role: "id", w: 1.0, type: "actions", act: "points" },
                            { title: "", role: "id", w: 1.0, type: "actions", act: "edit" },
                            { title: "", role: "id", w: 1.0, type: "actions", act: "delete" }
                        ]
                        onRowDoubleClicked: function (index) {
                            var row = Clients.customers.rows[index]
                            if (row) pointsDialog.openFor(row.id, row.name, row.points)
                        }
                        onActionClicked: function (index, act) {
                            var row = Clients.customers.rows[index]
                            if (!row) return
                            if (act === "points")
                                pointsDialog.openFor(row.id, row.name, row.points)
                            else if (act === "edit") {
                                if (!Security.unlocked) {
                                    Bridge.notify("Edición bloqueada",
                                        "Desbloquea la edición desde el menú de usuario.",
                                        "warning")
                                    return
                                }
                                customerDialog.openFor(row.id)
                            } else if (act === "delete") {
                                if (!Security.unlocked) {
                                    Bridge.notify("Edición bloqueada",
                                        "Desbloquea la edición desde el menú de usuario.",
                                        "warning")
                                    return
                                }
                                deleteDialog.openFor(row.id, row.name)
                            }
                        }
                    }

                    EmptyState {
                        anchors.centerIn: parent
                        visible: customersTable.count === 0
                        glyph: "👥"
                        title: "Sin clientes"
                        detail: "Registra un cliente o véndele algo: se crea en automático."
                    }
                }
            }
        }
    }

    CustomerDialog { id: customerDialog }
    CustomerPointsDialog { id: pointsDialog }

    ConfirmDialog {
        id: deleteDialog
        property int targetId: 0
        function openFor(id, name) {
            targetId = id
            message = "¿Eliminar a «" + name + "»? Se borran también sus " +
                      "puntos de fidelidad. Esta acción no se puede deshacer."
            open()
        }
        onConfirmed: {
            var r = Clients.delete_customer(targetId)
            Bridge.notify("Clientes", r.message || "", r.ok ? "success" : "error")
        }
    }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "nuevoCliente")
                customerDialog.openFor(0)
        }
    }
}
