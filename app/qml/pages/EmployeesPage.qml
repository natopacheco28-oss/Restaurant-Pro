import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Empleados: usuarios de la APK (meseros y cocina) con nombre + PIN y rol.
 * Alta, edición, PIN, activar/desactivar y baja (con su historial de
 * comandas creadas desde la APK). Muestra su desempeño del mes.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property string roleFilter: "todos"
    readonly property var rows: Waiters.waiters.rows
    readonly property var filtered: rows.filter(function (r) {
        var q = search.text.trim().toLowerCase()
        if (roleFilter !== "todos" && r.role !== roleFilter) return false
        return q.length === 0 || String(r.name).toLowerCase().indexOf(q) >= 0
    })
    function count(fn) { return rows.filter(fn).length }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.sectionGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Empleados"
            subtitle: "Usuarios de la APK: los meseros envían comandas y cocina recibe las órdenes"
            SecondaryButton {
                iconName: "smartphone"
                text: "Conexión APK"
                onClicked: { window.navigate("configuracion"); var p = window.pageItem("configuracion"); if (p) p.innerTab = 5 }
            }
            PrimaryButton {
                iconName: "user-plus"
                text: "Nuevo empleado"
                onClicked: window.requireUnlock("nuevoEmpleado")
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth >= 900 ? 4 : 2
            columnSpacing: Theme.cardGap
            rowSpacing: Theme.cardGap
            StatCard {
                Layout.fillWidth: true
                title: "Empleados activos"; value: page.count(function (r) { return Number(r.active) === 1 }) + " / " + page.rows.length
                iconName: "users"; kind: "accent"; detail: "Pueden iniciar sesión en la APK"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Meseros"; value: String(page.count(function (r) { return r.role !== "cocina" }))
                iconName: "concierge-bell"; kind: "accent"; detail: "Envían comandas desde la mesa"
                interactive: true; onClicked: page.roleFilter = "mesero"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Cocina"; value: String(page.count(function (r) { return r.role === "cocina" }))
                iconName: "chef-hat"; kind: "success"; detail: "Reciben y preparan las órdenes"
                interactive: true; onClicked: page.roleFilter = "cocina"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Sin PIN"; value: String(page.count(function (r) { return !r.has_pin }))
                iconName: "shield-alert"
                kind: page.count(function (r) { return !r.has_pin }) > 0 ? "warning" : "success"
                detail: "Asigna un PIN para mayor control"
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
                        id: search
                        Layout.preferredWidth: 260
                        placeholderOverride: "Buscar empleado…"
                    }
                    FilterDropdown {
                        Layout.preferredWidth: 170
                        textRole: "label"
                        model: [{ label: "Todos los roles", value: "todos" }, { label: "Meseros", value: "mesero" },
                                { label: "Cocina", value: "cocina" }]
                        currentIndex: page.roleFilter === "mesero" ? 1 : page.roleFilter === "cocina" ? 2 : 0
                        onActivated: function (idx) { page.roleFilter = model[idx].value }
                    }
                    Item { Layout.fillWidth: true }
                }
                DataTable {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.filtered
                    emptyIcon: "users"
                    emptyTitle: page.rows.length === 0 ? "Aún no hay empleados" : "Sin resultados"
                    emptyDetail: page.rows.length === 0 ? "Da de alta a tus meseros y al personal de cocina." : "Prueba con otra búsqueda."
                    columns: [
                        { title: "Empleado", role: "name", w: 2.2 },
                        { title: "Rol", role: "roleLabel", w: 1.1, type: "badge", align: "center",
                          badges: { "Mesero": ["Mesero", "info"], "Cocina": ["Cocina", "success"] } },
                        { title: "PIN", role: "pinLabel", w: 1, type: "badge", align: "center", hideBelow: 820,
                          badges: { "Con PIN": ["Con PIN", "success"], "Sin PIN": ["Sin PIN", "warning"] } },
                        { title: "Comandas (mes)", role: "comandas_month", w: 1.2, fmt: "int", align: "right", hideBelow: 960 },
                        { title: "Ventas (mes)", role: "sales_month", w: 1.3, fmt: "money", align: "right", hideBelow: 1040 },
                        { title: "Estado", role: "estado", w: 1.1, type: "badge", align: "center",
                          badges: { "Activo": ["Activo", "success"], "Inactivo": ["Inactivo", "neutral"] } },
                        { title: "", role: "id", px: 128, type: "actions",
                          acts: [{ act: "toggle", icon: "power", tip: "Activar / desactivar acceso" }, "edit", "delete"] }
                    ]
                    onRowDoubleClicked: function (index) { window.requireUnlock("editarEmpleado:" + page.filtered[index].id) }
                    onActionClicked: function (index, act) {
                        var row = page.filtered[index]
                        if (act === "edit") { window.requireUnlock("editarEmpleado:" + row.id); return }
                        if (!Security.unlocked) {
                            Bridge.notify("Edición bloqueada", "Desbloquea la edición desde el menú de usuario.", "warning")
                            return
                        }
                        if (act === "toggle") {
                            var r = Waiters.set_active(row.id, Number(row.active) !== 1)
                            Bridge.notify("Empleados", r.message || "", r.ok ? "success" : "error")
                        } else if (act === "delete") {
                            deleteDialog.openFor(row)
                        }
                    }
                }
            }
        }
    }

    // ---------- alta ----------
    DialogWindow {
        id: addDialog
        title: "Nuevo empleado"
        preferredWidth: 520
        function openNew() {
            nameF.text = ""; pinF.text = ""; roleC.currentIndex = 0; errorText.text = ""
            open()
            nameF.forceActiveFocus()
        }
        function save() {
            var r = Waiters.add_waiter(nameF.text.trim(), pinF.text.trim(), roleC.currentIndex === 1 ? "cocina" : "mesero")
            if (!r.ok) { errorText.text = r.message; return }
            Bridge.notify("Empleados", r.message || "", "success")
            close()
        }
        ColumnLayout {
            width: parent.width
            spacing: Theme.formRowGap
            FormField {
                label: "Nombre"; required: true
                helper: "Con este nombre inicia sesión en la APK"
                Field { id: nameF; objectName: "waiterNameField"; placeholderOverride: "Ej. Ana López" }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 12
                FormField {
                    label: "Rol"
                    Combo { id: roleC; objectName: "waiterRoleCombo"; model: ["Mesero", "Cocina"] }
                }
                FormField {
                    label: "PIN (opcional)"
                    helper: "4 a 6 dígitos"
                    Field {
                        id: pinF
                        objectName: "waiterPinField"
                        placeholderOverride: "Ej. 1234"
                        iconName: "key-round"
                        echoMode: TextInput.Password
                        validator: RegularExpressionValidator { regularExpression: /^[0-9]{0,6}$/ }
                    }
                }
            }
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: infoRow.implicitHeight + 20
                radius: Theme.buttonRadius
                color: T.infoBg
                border.width: 1
                border.color: "#BFDBFE"
                RowLayout {
                    id: infoRow
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 10
                    Icon { name: "info"; size: Theme.iconButton; color: T.accent; Layout.alignment: Qt.AlignTop }
                    Text {
                        Layout.fillWidth: true
                        text: "Al abrir la APK, el empleado elige su rol e inicia sesión con su nombre y PIN. "
                            + "Funciona por WiFi o Ethernet en la misma red que esta caja."
                        font.pixelSize: Theme.fontSmall
                        color: T.text
                        wrapMode: Text.WordWrap
                    }
                }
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
                SecondaryButton { text: "Cancelar"; onClicked: addDialog.close() }
                PrimaryButton {
                    iconName: "user-plus"
                    text: "Registrar empleado"
                    enabled: nameF.text.trim().length >= 2
                    onClicked: addDialog.save()
                }
            }
        }
    }

    WaiterEditDialog { id: waiterEditDialog }

    ConfirmDialog {
        id: deleteDialog
        property int targetId: 0
        heading: "Eliminar empleado"
        confirmText: "Eliminar"
        destructive: true
        function openFor(row) {
            targetId = row.id
            var n = Waiters.history_count(row.id)
            message = "¿Eliminar a «" + row.name + "» (" + row.roleLabel + ")? Ya no podrá iniciar sesión en la APK. "
                    + "También se eliminarán las comandas que creó desde la APK"
                    + (n > 0 ? " (" + n + (n === 1 ? " comanda)" : " comandas)") : " (no tiene)")
                    + ". Las ventas cobradas y las comandas de otros no se tocan."
            open()
        }
        onConfirmed: {
            var r = Waiters.delete_waiter(targetId)
            Bridge.notify("Empleados", r.message || "", r.ok ? "success" : "error")
        }
    }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "nuevoEmpleado") addDialog.openNew()
            else if (String(action).indexOf("editarEmpleado:") === 0) {
                var id = Number(String(action).split(":")[1])
                for (var i = 0; i < page.rows.length; i++) {
                    var r = page.rows[i]
                    if (r.id === id) { waiterEditDialog.openFor(r.id, r.name, r.has_pin, r.role); break }
                }
            }
        }
    }
}
