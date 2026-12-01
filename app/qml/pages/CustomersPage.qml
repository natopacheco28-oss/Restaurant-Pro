import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Clientes: alta, edición, baja y puntos de fidelidad (valor del punto en
   Ajustes → Seguridad).
   Los clientes se registran en automático al vender; aquí se administran
   manualmente y se consulta/ajusta su saldo de puntos. */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    readonly property var stats: {
        var rows = Clients.customers.rows, pts = 0, visits = 0, active = 0
        for (var i = 0; i < rows.length; i++) {
            pts += Number(rows[i].points || 0)
            visits += Number(rows[i].visits || 0)
            if (Number(rows[i].active) === 1) active++
        }
        return { points: pts, visits: visits, active: active }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.cardGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Clientes"
            subtitle: Clients.customers.count + " clientes" +
                      (Clients.enabled ? " · puntos de fidelidad activos"
                                       : " · puntos apagados (Configuración › Seguridad)")
            AppButton {
                iconName: "plus"
                text: "Nuevo cliente"
                onClicked: window.requireUnlock("nuevoCliente")
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.width < 760 ? 2 : 4
            columnSpacing: Theme.cardGap
            rowSpacing: Theme.cardGap
            StatCard { Layout.fillWidth: true; title: "Clientes"; iconName: "users"
                       value: String(Clients.customers.count); detail: "Registrados en el sistema" }
            StatCard { Layout.fillWidth: true; title: "Activos"; iconName: "user-check"; kind: "success"
                       value: String(page.stats.active); detail: "Disponibles en cobro y comandas" }
            StatCard { Layout.fillWidth: true; title: "Visitas"; iconName: "repeat"
                       value: String(page.stats.visits); detail: "Compras acumuladas" }
            StatCard { Layout.fillWidth: true; title: "Puntos en circulación"; iconName: "star"; kind: "warning"
                       value: String(page.stats.points)
                       detail: Clients.enabled
                               ? "Valen " + Clients.points_money(page.stats.points) +
                                 " (1 punto = " + Clients.points_money(1) + ")"
                               : "Programa de puntos apagado" }
        }

        Card {
            Layout.fillWidth: true
            Layout.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        SearchField {
                            id: searchInput
                            objectName: "customerSearch"
                            Layout.fillWidth: true
                            Layout.maximumWidth: 320
                            placeholderOverride: "Buscar por nombre o teléfono…"
                            onSearched: function (text) { Clients.refresh(text) }
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: "Doble clic en un cliente para ver sus puntos"
                            font.pixelSize: Theme.fontSmall
                            color: T.textSec
                            elide: Text.ElideRight
                            Layout.maximumWidth: 320
                        }
                    }

                    DataTable {
                        id: customersTable
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Clients.customers
                        emptyIcon: "users"
                        emptyTitle: searchInput.text.length > 0 ? "Sin resultados" : "Sin clientes"
                        emptyDetail: searchInput.text.length > 0
                                     ? "Prueba con otro nombre o teléfono."
                                     : "Registra un cliente o véndele algo: se crea en automático."
                        columns: [
                            { title: "Nombre", role: "name", w: 2.4 },
                            { title: "Teléfono", role: "phone", w: 1.6, hideBelow: 640 },
                            { title: "Puntos", role: "points", w: 0.9, fmt: "int", align: "right" },
                            { title: "Visitas", role: "visits", w: 0.9, fmt: "int", align: "right", hideBelow: 720 },
                            { title: "Estado", role: "active", w: 1.0, type: "badge", align: "center",
                              badges: { "1": ["Activo", "success"], "0": ["Inactivo", "neutral"] } },
                            { title: "", role: "id", px: 124, type: "actions", acts: ["points", "edit", "delete"] }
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
