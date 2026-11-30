import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import QtQuick.Dialogs
import Theme
import "../components"

/*
 * Gastos operativos: renta, servicios, nómina, mantenimiento… (lo que NO
 * es compra de insumos al almacén). Periodos rápidos, filtros, totales por
 * categoría, ABM y exportación a Excel/CSV. Alimenta Inicio y Reportes.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property string preset: "mes"
    readonly property bool wide: availableWidth >= 1100

    Component.onCompleted: Business.expense_period(preset)

    function setPreset(p) { preset = p; Business.expense_period(p) }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.sectionGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Gastos"
            subtitle: "Egresos del negocio que no son compras de insumos"
            SecondaryButton {
                iconName: "download"
                text: "Exportar"
                enabled: Business.expenses.count > 0
                onClicked: exportDialog.open()
            }
            PrimaryButton {
                iconName: "plus"
                text: "Registrar gasto"
                onClicked: window.requireUnlock("nuevoGasto")
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth >= 900 ? 3 : 1
            columnSpacing: Theme.cardGap
            rowSpacing: Theme.cardGap
            StatCard {
                Layout.fillWidth: true
                title: "Total del periodo"
                value: Bridge.money(Business.expenseTotal)
                iconName: "wallet"; kind: "warning"
                detail: Business.expenseCount + (Business.expenseCount === 1 ? " gasto registrado" : " gastos registrados")
            }
            StatCard {
                Layout.fillWidth: true
                title: "Categoría principal"
                value: Business.expensesByCategory.length > 0 ? Business.expensesByCategory[0].label : "—"
                iconName: "chart-pie"; kind: "accent"
                detail: Business.expensesByCategory.length > 0 ? Bridge.money(Business.expensesByCategory[0].value) : "Sin gastos en el periodo"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Gasto promedio"
                value: Bridge.money(Business.expenseCount > 0 ? Business.expenseTotal / Business.expenseCount : 0)
                iconName: "calculator"; kind: "accent"
                detail: "Por registro en el periodo"
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Theme.cardGap

            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                ColumnLayout {
                    anchors.fill: parent
                    spacing: Theme.cardGap
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        Repeater {
                            model: [{ k: "hoy", l: "Hoy" }, { k: "semana", l: "Semana" }, { k: "mes", l: "Mes" },
                                    { k: "anio", l: "Año" }, { k: "todo", l: "Todo" }]
                            delegate: AppButton {
                                required property var modelData
                                size: "small"
                                height: Theme.searchHeight
                                variant: page.preset === modelData.k ? "primary" : "secondary"
                                text: modelData.l
                                onClicked: page.setPreset(modelData.k)
                            }
                        }
                        SearchField {
                            id: search
                            width: 240
                            compact: true
                            placeholderOverride: "Buscar concepto o proveedor…"
                            onSearched: function (text) {
                                var f = Business.expenseFilter
                                Business.filter_expenses(f.date_from, f.date_to, f.category, text)
                            }
                        }
                        FilterDropdown {
                            width: 220
                            model: ["Todas las categorías"].concat(Business.expenseCategories)
                            onActivated: function (idx) {
                                var f = Business.expenseFilter
                                Business.filter_expenses(f.date_from, f.date_to,
                                                         idx === 0 ? "" : Business.expenseCategories[idx - 1], search.text)
                            }
                        }
                    }
                    DataTable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Business.expenses
                        emptyIcon: "wallet"
                        emptyTitle: "Sin gastos en el periodo"
                        emptyDetail: "Registra renta, servicios, nómina u otros egresos."
                        columns: [
                            { title: "Fecha", role: "date", w: 1.1 },
                            { title: "Concepto", role: "concept", w: 2.4 },
                            { title: "Categoría", role: "category", w: 1.6, type: "badge", align: "center", hideBelow: 760,
                              badges: { "Renta": ["Renta", "info"], "Nómina": ["Nómina", "info"],
                                        "Servicios (luz, agua, gas)": ["Servicios", "warning"], "Insumos": ["Insumos", "success"],
                                        "Mantenimiento": ["Mantenimiento", "warning"], "Publicidad": ["Publicidad", "info"],
                                        "Impuestos": ["Impuestos", "danger"], "Otros": ["Otros", "neutral"] } },
                            { title: "Proveedor", role: "supplier", w: 1.5, hideBelow: 980 },
                            { title: "Método", role: "methodLabel", w: 1.1, hideBelow: 880 },
                            { title: "Monto", role: "amount", w: 1.2, fmt: "money", align: "right" },
                            { title: "", role: "id", px: 92, type: "actions", acts: ["edit", "delete"] }
                        ]
                        onRowDoubleClicked: function (index) { window.requireUnlock("editarGasto:" + Business.expenses.rows[index].id) }
                        onActionClicked: function (index, act) {
                            var row = Business.expenses.rows[index]
                            if (act === "edit") window.requireUnlock("editarGasto:" + row.id)
                            else if (!Security.unlocked)
                                Bridge.notify("Edición bloqueada", "Desbloquea la edición desde el menú de usuario.", "warning")
                            else deleteDialog.openFor(row)
                        }
                    }
                }
            }

            Card {
                visible: page.wide
                Layout.preferredWidth: 320
                Layout.fillHeight: true
                title: "Por categoría"
                subtitle: "Distribución del periodo"
                BarList {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    model: Business.expensesByCategory
                    money: true
                    barColor: T.warning
                    maxRows: 8
                }
                EmptyState {
                    anchors.fill: parent
                    visible: Business.expensesByCategory.length === 0
                    iconName: "chart-pie"
                    title: "Sin datos"
                    detail: "Aún no hay gastos en el periodo."
                }
            }
        }
    }

    // ---------- alta / edición ----------
    DialogWindow {
        id: expenseDialog
        title: editId > 0 ? "Editar gasto" : "Registrar gasto"
        preferredWidth: 560
        property int editId: 0
        property var supplierOpts: []
        function openFor(id) {
            editId = id || 0
            supplierOpts = Business.supplier_options()
            var e = { concept: "", amount: "", category: "Otros", method: "efectivo",
                      date: Bridge.today(), supplier_id: 0, notes: "" }
            if (editId > 0) {
                var r = Business.get_expense(editId)
                if (r.ok) e = r.expense
            }
            conceptF.text = e.concept
            amountF.text = e.amount === "" ? "" : Number(e.amount).toFixed(2)
            dateF.text = e.date
            notesF.text = e.notes || ""
            categoryC.currentIndex = Math.max(0, Business.expenseCategories.indexOf(e.category))
            var m = Business.expenseMethods.map(function (x) { return x.value }).indexOf(e.method)
            methodC.currentIndex = Math.max(0, m)
            var s = supplierOpts.map(function (x) { return x.value }).indexOf(Number(e.supplier_id || 0))
            supplierC.currentIndex = Math.max(0, s)
            errorText.text = ""
            open()
            conceptF.forceActiveFocus()
        }
        function save() {
            var r = Business.save_expense({
                id: editId, concept: conceptF.text, amount: Number(amountF.text.replace(",", ".")),
                category: Business.expenseCategories[categoryC.currentIndex],
                method: Business.expenseMethods[methodC.currentIndex].value,
                date: dateF.text, supplier_id: supplierOpts[supplierC.currentIndex].value, notes: notesF.text })
            if (!r.ok) { errorText.text = r.message; return }
            Bridge.notify("Gastos", r.message, "success")
            close()
        }

        ColumnLayout {
            width: parent.width
            spacing: Theme.formRowGap
            FormField {
                label: "Concepto"; required: true
                Field { id: conceptF; placeholderOverride: "Ej. Recibo de luz de noviembre" }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 12
                rowSpacing: Theme.formRowGap
                FormField {
                    label: "Monto"; required: true
                    Field {
                        id: amountF
                        placeholderOverride: "0.00"
                        iconName: "dollar-sign"
                        validator: DoubleValidator { bottom: 0; decimals: 2; notation: DoubleValidator.StandardNotation }
                        inputMethodHints: Qt.ImhFormattedNumbersOnly
                    }
                }
                FormField {
                    label: "Fecha"; required: true
                    helper: "Formato AAAA-MM-DD"
                    Field { id: dateF; iconName: "calendar"; inputMask: "9999-99-99" }
                }
                FormField { label: "Categoría"; Combo { id: categoryC; model: Business.expenseCategories } }
                FormField {
                    label: "Método de pago"
                    Combo { id: methodC; model: Business.expenseMethods; textRole: "label" }
                }
            }
            FormField {
                label: "Proveedor (opcional)"
                Combo { id: supplierC; model: expenseDialog.supplierOpts; textRole: "label" }
            }
            FormField { label: "Notas"; Field { id: notesF; placeholderOverride: "Folio de factura, observaciones…" } }
            Text {
                id: errorText
                Layout.fillWidth: true
                visible: text.length > 0
                color: T.danger
                font.pixelSize: Theme.fontSmall
                wrapMode: Text.WordWrap
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 8
                spacing: 8
                Item { Layout.fillWidth: true }
                SecondaryButton { text: "Cancelar"; onClicked: expenseDialog.close() }
                PrimaryButton {
                    iconName: "check"
                    text: expenseDialog.editId > 0 ? "Guardar cambios" : "Registrar gasto"
                    enabled: conceptF.text.trim().length >= 2 && Number(amountF.text.replace(",", ".")) > 0
                    onClicked: expenseDialog.save()
                }
            }
        }
    }

    ConfirmDialog {
        id: deleteDialog
        property int targetId: 0
        heading: "Eliminar gasto"
        confirmText: "Eliminar"
        destructive: true
        function openFor(row) {
            targetId = row.id
            message = "¿Eliminar el gasto «" + row.concept + "» por " + Bridge.money(row.amount) + "?"
            open()
        }
        onConfirmed: {
            var r = Business.delete_expense(targetId)
            Bridge.notify(r.ok ? "Gasto eliminado" : "Error", r.message || "", r.ok ? "success" : "error")
        }
    }

    FileDialog {
        id: exportDialog
        title: "Exportar gastos"
        fileMode: FileDialog.SaveFile
        nameFilters: ["Excel (*.xlsx)", "CSV (*.csv)"]
        defaultSuffix: "xlsx"
        onAccepted: {
            var r = Business.export_expenses(selectedFile.toString())
            Bridge.notify(r.ok ? "Exportación lista" : "Error", r.message || "", r.ok ? "success" : "error")
        }
    }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "nuevoGasto") expenseDialog.openFor(0)
            else if (String(action).indexOf("editarGasto:") === 0)
                expenseDialog.openFor(Number(String(action).split(":")[1]))
        }
    }
}
