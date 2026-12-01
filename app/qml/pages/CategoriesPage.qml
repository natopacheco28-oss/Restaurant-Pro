import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Categorías del menú: alta, edición, orden de aparición (POS y APK) y
 * baja. Muestra cuántos productos tiene cada una y permite abrir sus
 * productos directamente.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    readonly property var rows: Catalog.categories.rows
    readonly property var filtered: {
        var q = search.text.trim().toLowerCase()
        var out = []
        for (var i = 0; i < rows.length; i++) {
            var c = rows[i]
            if (q.length > 0 && String(c.name).toLowerCase().indexOf(q) < 0) continue
            out.push({ id: c.id, name: c.name, sort: c.sort, product_count: c.product_count,
                       pos: i + 1, estado: Number(c.product_count) > 0 ? "Con productos" : "Vacía" })
        }
        return out
    }
    readonly property int emptyCount: rows.filter(function (c) { return Number(c.product_count) === 0 }).length
    readonly property int uncategorized: Catalog.products.rows.filter(function (p) { return !p.category_id }).length

    function guard(action) { window.requireUnlock(action) }

    // Mueve la categoría una posición (reasigna `sort` 10, 20, 30… a todas)
    function move(index, step) {
        var list = rows.slice()
        var j = index + step
        if (j < 0 || j >= list.length) return
        var tmp = list[index]; list[index] = list[j]; list[j] = tmp
        for (var i = 0; i < list.length; i++) {
            if (Number(list[i].sort) !== (i + 1) * 10)
                Catalog.rename_category(list[i].id, list[i].name, (i + 1) * 10)
        }
        Catalog.refresh()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.sectionGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Categorías"
            subtitle: "Organizan el menú en el punto de venta y en la APK de meseros"
            SecondaryButton {
                iconName: "utensils"
                text: "Ver productos"
                onClicked: window.navigate("productos")
            }
            PrimaryButton {
                iconName: "plus"
                text: "Nueva categoría"
                onClicked: page.guard("nuevaCategoria")
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth >= 900 ? 3 : 1
            columnSpacing: Theme.cardGap
            rowSpacing: Theme.cardGap
            StatCard {
                Layout.fillWidth: true
                title: "Categorías"; value: String(page.rows.length)
                iconName: "tags"; kind: "accent"; detail: "Registradas en el menú"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Sin productos"; value: String(page.emptyCount)
                iconName: "folder-open"; kind: page.emptyCount > 0 ? "warning" : "success"
                detail: "Categorías vacías"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Productos sin categoría"; value: String(page.uncategorized)
                iconName: "circle-help"; kind: page.uncategorized > 0 ? "warning" : "success"
                detail: "Asígnales una desde Productos"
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
                    SearchField {
                        id: search
                        Layout.preferredWidth: 260
                        placeholderOverride: "Buscar categoría…"
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: "Usa las flechas para cambiar el orden en el punto de venta"
                        font.pixelSize: Theme.fontSmall
                        color: T.textSec
                        visible: page.availableWidth > 760
                    }
                }
                DataTable {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.filtered
                    sortable: false
                    emptyIcon: "tags"
                    emptyTitle: page.rows.length === 0 ? "Aún no hay categorías" : "Sin resultados"
                    emptyDetail: page.rows.length === 0 ? "Crea categorías como Bebidas, Entradas o Postres." : "Prueba con otra búsqueda."
                    columns: [
                        { title: "#", role: "pos", px: 56, align: "center" },
                        { title: "Categoría", role: "name", w: 3 },
                        { title: "Productos", role: "product_count", w: 1.2, fmt: "int", align: "right" },
                        { title: "Estado", role: "estado", w: 1.2, type: "badge", align: "center", hideBelow: 700,
                          badges: { "Con productos": ["Con productos", "success"], "Vacía": ["Vacía", "neutral"] } },
                        { title: "", role: "id", px: 196, type: "actions",
                          acts: [{ act: "up", icon: "arrow-up", tip: "Subir" },
                                 { act: "down", icon: "arrow-down", tip: "Bajar" },
                                 { act: "open", icon: "external-link", tip: "Ver sus productos" },
                                 "edit", "delete"] }
                    ]
                    onRowDoubleClicked: function (index) { page.guard("editarCategoria:" + page.filtered[index].id) }
                    onActionClicked: function (index, act) {
                        var row = page.filtered[index]
                        var full = page.rows.map(function (c) { return c.id }).indexOf(row.id)
                        if (act === "open") {
                            window.navigate("productos")
                            var p = window.pageItem("productos")
                            if (p) p.categoryId = row.id
                        } else if (act === "edit") {
                            page.guard("editarCategoria:" + row.id)
                        } else if (!Security.unlocked) {
                            Bridge.notify("Edición bloqueada", "Desbloquea la edición desde el menú de usuario.", "warning")
                        } else if (act === "up" || act === "down") {
                            page.move(full, act === "up" ? -1 : 1)
                        } else if (act === "delete") {
                            deleteDialog.openFor(row)
                        }
                    }
                }
            }
        }
    }

    CategoryDialog { id: categoryDialog }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "nuevaCategoria") categoryDialog.openFor(null)
            else if (String(action).indexOf("editarCategoria:") === 0)
                categoryDialog.openFor(Number(String(action).split(":")[1]))
        }
    }

    ConfirmDialog {
        id: deleteDialog
        property int targetId: 0
        heading: "Eliminar categoría"
        destructive: true
        confirmText: "Eliminar"
        function openFor(row) {
            targetId = row.id
            message = "¿Eliminar la categoría «" + row.name + "»?" + (Number(row.product_count) > 0
                      ? " Sus " + row.product_count + " productos quedarán sin categoría (no se borran)." : "")
            open()
        }
        onConfirmed: {
            var r = Catalog.delete_category(targetId)
            Bridge.notify(r.ok ? "Categoría eliminada" : "Error", r.message || "", r.ok ? "success" : "error")
        }
    }
}
