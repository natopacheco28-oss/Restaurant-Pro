import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Almacén con pestañas internas: Insumos, Kardex, Caducidad y Obsoletos.
 * KPIs arriba, tablas profesionales y ABM de insumos/movimientos.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property int innerTab: 0

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.cardGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Inventario"
            subtitle: Inventory.ingredients.count + " insumos · valor " +
                      Bridge.money(Inventory.inventoryValue)
            AppButton {
                variant: "secondary"
                iconName: "download"
                text: "Registrar movimiento"
                onClicked: window.requireUnlock("registrarMovimiento")
            }
            AppButton {
                iconName: "plus"
                text: "Nuevo insumo"
                onClicked: window.requireUnlock("nuevoInsumo")
            }
        }

        // ---------- KPIs ----------
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.cardGap
            KpiCard {
                title: "Stock bajo"
                iconName: "triangle-alert"
                value: String(Stats.lowCount)
                accentKind: Stats.lowCount > 0 ? "warning" : "success"
                detail: "insumos en o bajo el mínimo"
            }
            KpiCard {
                title: "Por caducar"
                iconName: "calendar-clock"
                value: String(Stats.expiringCount)
                accentKind: Stats.expiringCount > 0 ? "warning" : "success"
                detail: "lotes dentro del umbral de aviso"
            }
            KpiCard {
                title: "Vencidos"
                iconName: "calendar-x"
                value: String(Stats.expiredCount)
                accentKind: Stats.expiredCount > 0 ? "danger" : "success"
                detail: "lotes vencidos en almacén"
            }
            KpiCard {
                title: "Obsoletos"
                iconName: "archive"
                value: String(Stats.staleCount)
                accentKind: Stats.staleCount > 0 ? "warning" : "success"
                detail: "insumos sin salida en el periodo"
            }
        }

        // ---------- pestañas internas ----------
        TabBar {
            objectName: "inventoryTabs"
            Layout.fillWidth: true
            currentIndex: page.innerTab
            onActivated: function (i) { page.innerTab = i }
            tabs: [{ text: "Insumos", icon: "package", count: Inventory.ingredients.count },
                   { text: "Kardex", icon: "arrow-left-right" },
                   { text: "Caducidad", icon: "calendar-clock", count: Stats.expiringCount + Stats.expiredCount },
                   { text: "Obsoletos", icon: "archive", count: Stats.staleCount }]
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: page.innerTab

            // ============ TAB 1: INSUMOS ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        Field {
                            id: ingSearch
                            Layout.preferredWidth: 240
                            placeholderOverride: "Buscar insumo, tipo o proveedor…"
                            onTextChanged: ingTimer.restart()
                        }
                        Timer { id: ingTimer; interval: 220; onTriggered: Inventory.set_search(ingSearch.text) }
                        Text { text: "Tipo:"; font.pixelSize: 12; color: T.textSec }
                        Combo {
                            id: typeFilter
                            Layout.preferredWidth: 170
                            model: ["Todos"].concat(Inventory.type_options())
                            onActivated: function (idx) {
                                Inventory.set_type_filter(
                                    idx === 0 ? "" : Inventory.type_options()[idx - 1])
                            }
                            Connections {
                                target: Inventory
                                function onDataChanged() {
                                    var opts = ["Todos"].concat(Inventory.type_options())
                                    if (typeFilter.model.length !== opts.length
                                        || typeFilter.currentIndex >= opts.length)
                                        typeFilter.model = opts
                                }
                            }
                        }
                    }

                    DataTable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Inventory.ingredients
                        columns: [
                            { title: "Insumo", role: "name", w: 2.2 },
                            { title: "Tipo", role: "itype", w: 1.3, type: "badge", align: "center" },
                            { title: "Stock", role: "stock", w: 1.0, fmt: "qty", align: "right" },
                            { title: "Unidad", role: "unit", w: 0.8 },
                            { title: "Mínimo", role: "min_stock", w: 0.9, fmt: "qty", align: "right" },
                            { title: "Costo", role: "cost", w: 1.0, fmt: "money", align: "right" },
                            { title: "Proveedor", role: "supplier", w: 1.4 },
                            { title: "Estado", role: "estado", w: 1.2, type: "badge", align: "center" },
                            { title: "", role: "id", w: 1.1, type: "actions" }
                        ]
                        onRowDoubleClicked: function (index) {
                            if (Security.unlocked)
                                ingredientDialog.openFor(Inventory.ingredients.rows[index].id)
                        }
                        onActionClicked: function (index, act) {
                            var row = Inventory.ingredients.rows[index]
                            if (act === "edit")
                                Security.unlocked ? ingredientDialog.openFor(row.id)
                                                  : editLockedWarn()
                            else
                                deleteIngDialog.openFor(row.id, row.name)
                        }
                    }
                }
            }

            // ============ TAB 2: KARDEX ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Combo {
                            id: filterIngredient
                            Layout.preferredWidth: 210
                            model: [{ label: "Todos los insumos", value: 0 }]
                                .concat(Inventory.ingredient_options())
                            textRole: "label"
                        }
                        Combo {
                            id: filterType
                            Layout.preferredWidth: 150
                            model: [{ label: "Todos los tipos", value: "" }]
                                .concat(Inventory.movementTypes.rows)
                            textRole: "label"
                        }
                        Field {
                            id: filterReason
                            Layout.preferredWidth: 170
                            placeholderOverride: "Motivo o nota…"
                        }
                        AppButton {
                            variant: "secondary"
                            text: "Filtrar"
                            onClicked: Inventory.filter_movements(
                                filterIngredient.model[filterIngredient.currentIndex].value,
                                filterType.model[filterType.currentIndex].value,
                                "", "", filterReason.text)
                        }
                    }

                    DataTable {
                        id: kardexTable
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Inventory.filteredMovements
                        columns: [
                            { title: "Fecha", role: "datetime", w: 2 },
                            { title: "Insumo", role: "ingredient_name", w: 2.2 },
                            { title: "Tipo", role: "type", w: 1.1, type: "badge", align: "center" },
                            { title: "Cantidad", role: "quantity", w: 1.1, fmt: "qty", align: "right" },
                            { title: "Unidad", role: "unit", w: 0.9 },
                            { title: "Lote", role: "lot_number", w: 1 },
                            { title: "Costo", role: "unit_cost", w: 1.1, fmt: "money", align: "right" },
                            { title: "Motivo / Nota", role: "reason", w: 2 }
                        ]
                    }
                }
            }

            // ============ TAB 3: CADUCIDAD ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8
                    Text {
                        text: "Lotes activos ordenados por urgencia (FEFO)"
                        font.pixelSize: 12
                        color: T.textSec
                    }
                    DataTable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Inventory.lots
                        columns: [
                            { title: "Insumo", role: "ingredient_name", w: 2.4 },
                            { title: "Lote", role: "lot_number", w: 1.4 },
                            { title: "Caduca", role: "expiration_date", w: 1.4 },
                            { title: "Días", role: "days_left", w: 0.9, fmt: "int", align: "right" },
                            { title: "Cantidad", role: "quantity", w: 1.1, fmt: "qty", align: "right" },
                            { title: "Valor", role: "value", w: 1.2, fmt: "money", align: "right" },
                            { title: "Estado", role: "estado", w: 1.4, type: "badge", align: "center" }
                        ]
                    }
                }
            }

            // ============ TAB 4: OBSOLETOS ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8
                    Text {
                        text: "Insumos con existencia sin salidas recientes"
                        font.pixelSize: 12
                        color: T.textSec
                    }
                    DataTable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Inventory.stale
                        columns: [
                            { title: "Insumo", role: "name", w: 2.4 },
                            { title: "Stock", role: "stock", w: 1.1, fmt: "qty", align: "right" },
                            { title: "Unidad", role: "unit", w: 0.9 },
                            { title: "Días sin salida", role: "days_stale", w: 1.4, fmt: "int", align: "right" },
                            { title: "Valor detenido", role: "value", w: 1.4, fmt: "money", align: "right" }
                        ]
                    }
                    AppButton {
                        Layout.alignment: Qt.AlignRight
                        iconName: "receipt"
                        text: "Generar lista de compras sugerida"
                        enabled: Security.unlocked
                        onClicked: Bridge.navigate(3)
                    }
                }
            }
        }
    }

    function editLockedWarn() {
        Bridge.notify("Edición bloqueada",
                      "Desbloquea la edición desde el menú de usuario.", "warning")
    }

    IngredientDialog { id: ingredientDialog }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "nuevoInsumo")
                ingredientDialog.openFor(null)
            else if (action === "registrarMovimiento")
                movementDialog.openFor("entrada")
        }
    }
    MovementDialog { id: movementDialog }

    ConfirmDialog {
        id: deleteIngDialog
        property int targetId: 0
        function openFor(id, name) {
            targetId = id
            message = "¿Eliminar el insumo \"" + name + "\"? Se borrará su " +
                      "kardex y sus lotes."
            open()
        }
        onConfirmed: {
            var r = Inventory.delete_ingredient(targetId)
            Bridge.notify(r.ok ? "Insumo eliminado" : "Error",
                          r.message || "", r.ok ? "success" : "error")
        }
    }
}
