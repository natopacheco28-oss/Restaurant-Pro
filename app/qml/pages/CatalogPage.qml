import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Productos: catálogo del menú con fotografía, búsqueda, filtros por
 * categoría y disponibilidad, vista de tabla o de tarjetas y ABM completo.
 * Las categorías se administran en su propia página (Catálogo → Categorías).
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property string view: SettingsCtl.get("ui.products_view") || "tabla"
    property int categoryId: -1          // -1 = todas, 0 = sin categoría
    property string availability: "todos"

    readonly property var filtered: {
        var rows = Catalog.products.rows
        var out = []
        for (var i = 0; i < rows.length; i++) {
            var r = rows[i]
            if (categoryId === 0 && r.category_id) continue
            if (categoryId > 0 && Number(r.category_id) !== categoryId) continue
            if (availability === "si" && !Number(r.available)) continue
            if (availability === "no" && Number(r.available)) continue
            out.push(r)
        }
        return out
    }
    readonly property int unavailableCount: {
        var n = 0
        var rows = Catalog.products.rows
        for (var i = 0; i < rows.length; i++) if (!Number(rows[i].available)) n++
        return n
    }
    readonly property int withPhotoCount: {
        var n = 0
        var rows = Catalog.products.rows
        for (var i = 0; i < rows.length; i++) if (String(rows[i].image || "").length > 0) n++
        return n
    }

    function setView(v) { view = v; SettingsCtl.set("ui.products_view", v) }
    function lockedWarn() {
        Bridge.notify("Edición bloqueada", "Desbloquea la edición desde el menú de usuario.", "warning")
    }
    function edit(id) {
        if (Security.unlocked) productDialog.openFor(id)
        else window.requireUnlock("editarProducto:" + id)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.sectionGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Productos"
            subtitle: Catalog.products.count + " productos · " + Catalog.categories.count + " categorías"
            SecondaryButton {
                iconName: "tags"
                text: "Categorías"
                onClicked: window.navigate("categorias")
            }
            SecondaryButton {
                iconName: "list-checks"
                text: "Modificadores"
                onClicked: window.navigate("modificadores")
            }
            PrimaryButton {
                iconName: "plus"
                text: "Nuevo producto"
                onClicked: window.requireUnlock("nuevoProducto")
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth >= 900 ? 4 : 2
            columnSpacing: Theme.cardGap
            rowSpacing: Theme.cardGap
            StatCard {
                Layout.fillWidth: true
                title: "Productos"; value: String(Catalog.products.count)
                iconName: "utensils"; kind: "accent"; detail: "En el menú"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Disponibles"; value: String(Catalog.products.count - page.unavailableCount)
                iconName: "circle-check"; kind: "success"; detail: "A la venta ahora"
                interactive: true; onClicked: page.availability = "si"
            }
            StatCard {
                Layout.fillWidth: true
                title: "No disponibles"; value: String(page.unavailableCount)
                iconName: "circle-slash"; kind: page.unavailableCount > 0 ? "warning" : "success"
                detail: "Ocultos en el punto de venta"
                interactive: true; onClicked: page.availability = "no"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Con fotografía"; value: page.withPhotoCount + " / " + Catalog.products.count
                iconName: "image"; kind: "accent"; detail: "Se muestran en POS y APK"
            }
        }

        Card {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ColumnLayout {
                anchors.fill: parent
                spacing: Theme.cardGap

                // ---------- barra de herramientas ----------
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    SearchField {
                        id: searchInput
                        width: 260
                        placeholderOverride: "Buscar producto…"
                        onSearched: function (text) { Catalog.set_search(text) }
                    }
                    FilterDropdown {
                        id: catFilter
                        width: 210
                        textRole: "label"
                        model: [{ label: "Todas las categorías", value: -1 },
                                { label: "Sin categoría", value: 0 }].concat(
                                   Catalog.categories.rows.map(function (c) { return { label: c.name, value: c.id } }))
                        currentIndex: {
                            for (var i = 0; i < model.length; i++) if (model[i].value === page.categoryId) return i
                            return 0
                        }
                        onActivated: function (idx) { page.categoryId = model[idx].value }
                    }
                    FilterDropdown {
                        width: 180
                        textRole: "label"
                        model: [{ label: "Todos", value: "todos" }, { label: "Disponibles", value: "si" },
                                { label: "No disponibles", value: "no" }]
                        currentIndex: page.availability === "si" ? 1 : page.availability === "no" ? 2 : 0
                        onActivated: function (idx) { page.availability = model[idx].value }
                    }
                    AppButton {
                        visible: page.categoryId !== -1 || page.availability !== "todos" || searchInput.text.length > 0
                        variant: "ghost"
                        size: "small"
                        height: Theme.searchHeight
                        iconName: "x"
                        text: "Limpiar filtros"
                        onClicked: { page.categoryId = -1; page.availability = "todos"; searchInput.clear() }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text {
                        Layout.fillWidth: true
                        text: page.filtered.length === Catalog.products.count
                              ? page.filtered.length + " productos"
                              : page.filtered.length + " de " + Catalog.products.count + " productos"
                        font.pixelSize: Theme.fontSmall
                        color: T.textSec
                    }
                    // selector de vista
                    Rectangle {
                        implicitWidth: viewRow.implicitWidth + 6
                        implicitHeight: 34
                        radius: Theme.buttonRadius
                        color: T.subtle
                        border.width: 1
                        border.color: T.border
                        Row {
                            id: viewRow
                            anchors.centerIn: parent
                            spacing: 2
                            Repeater {
                                model: [{ key: "tabla", icon: "list", tip: "Vista de tabla" },
                                        { key: "tarjetas", icon: "layout-grid", tip: "Vista de tarjetas" }]
                                delegate: IconButton {
                                    required property var modelData
                                    width: 32; height: 28
                                    iconName: modelData.icon
                                    tip: modelData.tip
                                    iconColor: page.view === modelData.key ? T.accent : T.textSec
                                    background: Rectangle {
                                        radius: 6
                                        color: page.view === modelData.key ? T.surface : "transparent"
                                        border.width: page.view === modelData.key ? 1 : 0
                                        border.color: T.border
                                    }
                                    onClicked: page.setView(modelData.key)
                                }
                            }
                        }
                    }
                }

                // ---------- tabla ----------
                DataTable {
                    id: productsTable
                    visible: page.view !== "tarjetas"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.filtered
                    emptyIcon: "utensils"
                    emptyTitle: Catalog.products.count === 0 ? "Aún no hay productos" : "Sin resultados"
                    emptyDetail: Catalog.products.count === 0 ? "Crea tu primer producto con «Nuevo producto»."
                                                              : "Prueba con otra búsqueda o filtro."
                    columns: [
                        { title: "Producto", role: "name", w: 3, type: "product", subRole: "category_name", imageRole: "image" },
                        { title: "Categoría", role: "category_name", w: 1.6, hideBelow: 760 },
                        { title: "Precio", role: "price", w: 1.1, fmt: "money", align: "right" },
                        { title: "Receta", role: "recipe_count", w: 1, fmt: "int", align: "right", hideBelow: 900 },
                        { title: "Estado", role: "available", w: 1.3, type: "badge", align: "center",
                          badges: { "1": ["Disponible", "success"], "0": ["No disponible", "neutral"],
                                    "true": ["Disponible", "success"], "false": ["No disponible", "neutral"] } },
                        { title: "", role: "id", px: 120, type: "actions",
                          acts: [{ act: "toggle", icon: "power", tip: "Activar / desactivar" }, "edit", "delete"] }
                    ]
                    onRowDoubleClicked: function (index) { page.edit(page.filtered[index].id) }
                    onActionClicked: function (index, act) {
                        var row = page.filtered[index]
                        if (act === "edit") { page.edit(row.id); return }
                        if (!Security.unlocked) { page.lockedWarn(); return }
                        if (act === "toggle") {
                            var r = Catalog.set_available(row.id, !Number(row.available))
                            if (!r.ok) Bridge.notify("Error", r.message || "", "error")
                        } else if (act === "delete") {
                            deleteDialog.openFor(row.id, row.name)
                        }
                    }
                }

                // ---------- tarjetas ----------
                GridView {
                    id: grid
                    visible: page.view === "tarjetas" && page.filtered.length > 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    C.ScrollBar.vertical: C.ScrollBar {}
                    readonly property int cols: Math.max(2, Math.floor((width + 16) / (Theme.posCardMinWidth + 16)))
                    cellWidth: Math.max(1, Math.floor(width / cols))
                    cellHeight: Theme.posCardHeight + 16
                    model: visible ? page.filtered : []
                    delegate: Item {
                        required property var modelData
                        width: grid.cellWidth
                        height: grid.cellHeight
                        ProductCard {
                            anchors.fill: parent
                            anchors.rightMargin: 16
                            anchors.bottomMargin: 16
                            name: modelData.name
                            category: modelData.category_name || "Sin categoría"
                            price: Bridge.money(Number(modelData.price))
                            image: modelData.image || ""
                            available: Number(modelData.available) === 1
                            actionIcon: "pencil"
                            actionTip: "Editar producto"
                            onAddClicked: page.edit(modelData.id)
                        }
                    }
                }
                EmptyState {
                    visible: page.view === "tarjetas" && page.filtered.length === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    iconName: "utensils"
                    title: Catalog.products.count === 0 ? "Aún no hay productos" : "Sin resultados"
                    detail: "Prueba con otra búsqueda o filtro."
                }
            }
        }
    }

    ProductDialog { id: productDialog }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "nuevoProducto")
                productDialog.openFor(null)
            else if (String(action).indexOf("editarProducto:") === 0)
                productDialog.openFor(Number(String(action).split(":")[1]))
        }
    }

    ConfirmDialog {
        id: deleteDialog
        property int targetId: 0
        heading: "Eliminar producto"
        destructive: true
        confirmText: "Eliminar"
        function openFor(id, name) {
            targetId = id
            message = "¿Eliminar «" + name + "»? Las ventas anteriores se conservan en el historial."
            open()
        }
        onConfirmed: {
            var r = Catalog.delete_product(targetId)
            Bridge.notify(r.ok ? "Producto eliminado" : "Error", r.message || "", r.ok ? "success" : "error")
        }
    }
}
