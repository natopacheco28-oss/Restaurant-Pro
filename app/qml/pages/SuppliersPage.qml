import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Proveedores: directorio con contacto, teléfono, correo y rubro.
 * Se vinculan por nombre con el campo «Proveedor» de los insumos del
 * almacén y con los gastos registrados.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property string status: "todos"
    readonly property var rows: Business.suppliers.rows
    readonly property var filtered: rows.filter(function (r) {
        return status === "todos" || (status === "activos" ? r.active === 1 : r.active !== 1)
    })
    readonly property int activeCount: rows.filter(function (r) { return r.active === 1 }).length
    readonly property real totalSpent: rows.reduce(function (a, r) { return a + Number(r.spent || 0) }, 0)
    readonly property int linkedIngredients: rows.reduce(function (a, r) { return a + Number(r.ingredients || 0) }, 0)

    Component.onCompleted: Business.refresh_suppliers()

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.sectionGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Proveedores"
            subtitle: "Directorio de proveedores vinculado al almacén y a los gastos"
            PrimaryButton {
                iconName: "plus"
                text: "Nuevo proveedor"
                onClicked: window.requireUnlock("nuevoProveedor")
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth >= 900 ? 3 : 1
            columnSpacing: Theme.cardGap
            rowSpacing: Theme.cardGap
            StatCard {
                Layout.fillWidth: true
                title: "Proveedores activos"; value: page.activeCount + " / " + page.rows.length
                iconName: "truck"; kind: "accent"; detail: "Disponibles para compras y gastos"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Insumos vinculados"; value: String(page.linkedIngredients)
                iconName: "boxes"; kind: "success"; detail: "Insumos del almacén con proveedor"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Gastos con proveedor"; value: Bridge.money(page.totalSpent)
                iconName: "wallet"; kind: "warning"; detail: "Suma histórica registrada en Gastos"
            }
        }

        Card {
            Layout.fillWidth: true
            Layout.fillHeight: true
            ColumnLayout {
                anchors.fill: parent
                spacing: Theme.cardGap
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    SearchField {
                        Layout.preferredWidth: 280
                        placeholderOverride: "Buscar nombre, contacto, teléfono o rubro…"
                        onSearched: function (text) { Business.set_supplier_search(text) }
                    }
                    FilterDropdown {
                        Layout.preferredWidth: 170
                        textRole: "label"
                        model: [{ label: "Todos", value: "todos" }, { label: "Activos", value: "activos" },
                                { label: "Inactivos", value: "inactivos" }]
                        onActivated: function (idx) { page.status = model[idx].value }
                    }
                    Item { Layout.fillWidth: true }
                }
                DataTable {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.filtered
                    emptyIcon: "truck"
                    emptyTitle: page.rows.length === 0 ? "Aún no hay proveedores" : "Sin resultados"
                    emptyDetail: page.rows.length === 0 ? "Registra a quién le compras insumos y servicios." : "Prueba con otra búsqueda o filtro."
                    columns: [
                        { title: "Proveedor", role: "name", w: 2.4, subRole: "category" },
                        { title: "Contacto", role: "contact", w: 1.6, hideBelow: 820 },
                        { title: "Teléfono", role: "phone", w: 1.4 },
                        { title: "Correo", role: "email", w: 2, hideBelow: 1000 },
                        { title: "Insumos", role: "ingredients", w: 0.9, fmt: "int", align: "right", hideBelow: 900 },
                        { title: "Estado", role: "estado", w: 1.1, type: "badge", align: "center",
                          badges: { "Activo": ["Activo", "success"], "Inactivo": ["Inactivo", "neutral"] } },
                        { title: "", role: "id", px: 92, type: "actions", acts: ["edit", "delete"] }
                    ]
                    onRowDoubleClicked: function (index) { window.requireUnlock("editarProveedor:" + page.filtered[index].id) }
                    onActionClicked: function (index, act) {
                        var row = page.filtered[index]
                        if (act === "edit") window.requireUnlock("editarProveedor:" + row.id)
                        else if (!Security.unlocked)
                            Bridge.notify("Edición bloqueada", "Desbloquea la edición desde el menú de usuario.", "warning")
                        else deleteDialog.openFor(row)
                    }
                }
            }
        }
    }

    // ---------- alta / edición ----------
    DialogWindow {
        id: supplierDialog
        title: editId > 0 ? "Editar proveedor" : "Nuevo proveedor"
        preferredWidth: 560
        property int editId: 0
        function openFor(id) {
            editId = id || 0
            var s = { name: "", contact: "", phone: "", email: "", category: "", notes: "", active: 1 }
            if (editId > 0) {
                var r = Business.get_supplier(editId)
                if (r.ok) s = r.supplier
            }
            nameF.text = s.name; contactF.text = s.contact; phoneF.text = s.phone
            emailF.text = s.email; categoryF.text = s.category; notesF.text = s.notes
            activeSw.checked = Number(s.active) === 1
            errorText.text = ""
            open()
            nameF.forceActiveFocus()
        }
        function save() {
            var r = Business.save_supplier({ id: editId, name: nameF.text, contact: contactF.text,
                                             phone: phoneF.text, email: emailF.text, category: categoryF.text,
                                             notes: notesF.text, active: activeSw.checked })
            if (!r.ok) { errorText.text = r.message; return }
            Bridge.notify("Proveedores", r.message, "success")
            close()
        }

        ColumnLayout {
            width: parent.width
            spacing: Theme.formRowGap
            Text { text: "Datos generales"; font.pixelSize: Theme.fontSmall; font.weight: Font.DemiBold; color: T.textSec }
            FormField {
                label: "Nombre o razón social"; required: true
                Field { id: nameF; placeholderOverride: "Ej. Carnes Selectas del Sur" }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 12
                rowSpacing: Theme.formRowGap
                FormField { label: "Rubro"; Field { id: categoryF; placeholderOverride: "Carnes, bebidas, limpieza…" } }
                FormField { label: "Persona de contacto"; Field { id: contactF; placeholderOverride: "Nombre" } }
                FormField { label: "Teléfono"; Field { id: phoneF; placeholderOverride: "984 000 0000"; inputMethodHints: Qt.ImhDialableCharactersOnly } }
                FormField { label: "Correo electrónico"; Field { id: emailF; placeholderOverride: "ventas@proveedor.com"; inputMethodHints: Qt.ImhEmailCharactersOnly } }
            }
            FormField {
                label: "Notas"
                helper: "Días de entrega, condiciones de pago, cuenta bancaria…"
                Field { id: notesF }
            }
            RowLayout {
                visible: supplierDialog.editId > 0
                spacing: 8
                Toggle { id: activeSw; checked: true }
                Text { text: activeSw.checked ? "Proveedor activo" : "Proveedor inactivo"; font.pixelSize: Theme.fontBody; color: T.text }
            }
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
                SecondaryButton { text: "Cancelar"; onClicked: supplierDialog.close() }
                PrimaryButton {
                    iconName: "check"
                    text: supplierDialog.editId > 0 ? "Guardar cambios" : "Registrar proveedor"
                    enabled: nameF.text.trim().length >= 2
                    onClicked: supplierDialog.save()
                }
            }
        }
    }

    ConfirmDialog {
        id: deleteDialog
        property int targetId: 0
        heading: "Eliminar proveedor"
        confirmText: "Eliminar"
        destructive: true
        function openFor(row) {
            targetId = row.id
            message = "¿Eliminar a «" + row.name + "»? Los gastos registrados se conservan sin proveedor "
                    + "y los insumos mantienen el nombre como texto."
            open()
        }
        onConfirmed: {
            var r = Business.delete_supplier(targetId)
            Bridge.notify(r.ok ? "Proveedor eliminado" : "Error", r.message || "", r.ok ? "success" : "error")
        }
    }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "nuevoProveedor") supplierDialog.openFor(0)
            else if (String(action).indexOf("editarProveedor:") === 0)
                supplierDialog.openFor(Number(String(action).split(":")[1]))
        }
    }
}
