import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme

/*
 * Tabla profesional del sistema de diseño.
 *
 * Encabezado #F8FAFC de 44 px (12 px semibold), filas de 52 px (13 px),
 * hover #F8FAFC, selección clara, ordenamiento al hacer clic en el
 * encabezado, paginación, acciones por registro, badges de estado,
 * miniaturas de producto y columnas adaptables al ancho.
 *
 *   model:   TableModel de Python (usa .rows) o arreglo JS de objetos
 *   columns: [{ title, role, w (peso) | px (ancho fijo),
 *               fmt: ""|"money"|"qty"|"int", align: "left"|"right"|"center",
 *               type: ""|"badge"|"actions"|"product"|"thumb",
 *               act: "edit"  |  acts: ["edit","delete", {act, icon, tip, danger}],
 *               subRole (product), imageRole (product/thumb),
 *               badges: { valor: ["Etiqueta", "success|warning|danger|info|neutral"] },
 *               sortable: false, hideBelow: 900 (oculta si la tabla es más angosta) }]
 *
 * Los índices emitidos SIEMPRE son los del modelo original (aunque la
 * tabla esté ordenada o paginada): `model.rows[index]` sigue siendo válido.
 */
Item {
    id: table

    property var model: null
    property var columns: []
    property int rowHeight: Theme.rowHeight
    property int currentRow: -1
    property int pageSize: 50
    property bool paginated: true
    property bool sortable: true
    property string sortRole: ""
    property bool sortAsc: true
    property string emptyIcon: "inbox"
    property string emptyTitle: ""
    property string emptyDetail: ""

    signal rowClicked(int index)
    signal rowDoubleClicked(int index)
    signal actionClicked(int index, string act)

    readonly property var rows: {
        if (!model) return []
        if (model.rows !== undefined) return model.rows || []
        if (Array.isArray(model)) return model
        return []
    }
    readonly property int count: rows.length
    property int page: 0

    readonly property var visibleColumns: {
        var out = []
        for (var i = 0; i < columns.length; i++) {
            var c = columns[i]
            if (c.hideBelow && width > 0 && width < c.hideBelow) continue
            out.push(c)
        }
        return out
    }
    readonly property var order: {
        var idx = []
        for (var i = 0; i < rows.length; i++) idx.push(i)
        if (sortRole.length === 0) return idx
        var role = sortRole, asc = sortAsc, data = rows
        idx.sort(function (a, b) {
            var va = data[a] ? data[a][role] : "", vb = data[b] ? data[b][role] : ""
            var na = Number(va), nb = Number(vb)
            var r
            if (va !== "" && vb !== "" && !isNaN(na) && !isNaN(nb)
                    && typeof va !== "boolean") r = na - nb
            else r = String(va === undefined || va === null ? "" : va)
                     .localeCompare(String(vb === undefined || vb === null ? "" : vb),
                                    undefined, { sensitivity: "base", numeric: true })
            return asc ? r : -r
        })
        return idx
    }
    readonly property int pageCount: Math.max(1, Math.ceil(order.length / Math.max(1, pageSize)))
    readonly property bool showFooter: paginated && order.length > pageSize
    readonly property var pageRows: showFooter
                                    ? order.slice(page * pageSize, (page + 1) * pageSize)
                                    : order
    onPageCountChanged: if (page > pageCount - 1) page = pageCount - 1
    onSortRoleChanged: page = 0

    readonly property int fixedWidth: {
        var s = 0
        for (var i = 0; i < visibleColumns.length; i++)
            if (visibleColumns[i].px) s += visibleColumns[i].px
        return s
    }
    readonly property real totalWeight: {
        var s = 0
        for (var i = 0; i < visibleColumns.length; i++)
            if (!visibleColumns[i].px) s += (visibleColumns[i].w || 1)
        return s || 1
    }
    readonly property int sidePad: 8
    function colWidth(c) {
        if (c.px) return c.px
        var avail = Math.max(0, list.width - 2 * sidePad - fixedWidth)
        return avail * (c.w || 1) / totalWeight
    }

    implicitHeight: 320

    // ---------- encabezado ----------
    Rectangle {
        id: header
        anchors { top: parent.top; left: parent.left; right: parent.right }
        height: Theme.tableHeaderHeight
        radius: 8
        color: T.subtle
        border.width: 1
        border.color: T.border

        Row {
            anchors.fill: parent
            anchors.leftMargin: table.sidePad
            anchors.rightMargin: table.sidePad
            Repeater {
                model: table.visibleColumns
                delegate: Item {
                    id: headCell
                    readonly property bool canSort: table.sortable && modelData.sortable !== false
                                                    && modelData.type !== "actions"
                                                    && (modelData.role || "").length > 0
                    readonly property bool sorted: table.sortRole === modelData.role
                                                   && (modelData.role || "").length > 0
                    width: table.colWidth(modelData)
                    height: header.height
                    Row {
                        // alineación del título = alineación de la columna (izq./centro/der.)
                        x: modelData.align === "center" ? Math.max(10, (parent.width - width) / 2)
                           : modelData.align === "right" ? parent.width - width - 10 : 10
                        width: Math.min(implicitWidth, parent.width - 20)
                        anchors.verticalCenter: parent.verticalCenter
                        layoutDirection: modelData.align === "right" ? Qt.RightToLeft : Qt.LeftToRight
                        spacing: 4
                        Text {
                            text: modelData.title || ""
                            font.pixelSize: Theme.fontSmall
                            font.weight: Font.DemiBold
                            color: headCell.sorted ? T.text : T.textSec
                            elide: Text.ElideRight
                            width: Math.min(implicitWidth, headCell.width - 20 - (sortIcon.visible ? 18 : 0))
                            horizontalAlignment: modelData.align === "right" ? Text.AlignRight : Text.AlignLeft
                        }
                        Icon {
                            id: sortIcon
                            visible: headCell.sorted || (headCell.canSort && headMouse.containsMouse)
                            anchors.verticalCenter: parent.verticalCenter
                            name: headCell.sorted ? (table.sortAsc ? "arrow-up" : "arrow-down")
                                                  : "arrow-up-down"
                            size: 13
                            color: headCell.sorted ? T.accent : T.textMuted
                        }
                    }
                    MouseArea {
                        id: headMouse
                        anchors.fill: parent
                        enabled: headCell.canSort
                        hoverEnabled: true
                        cursorShape: headCell.canSort ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: {
                            if (table.sortRole === modelData.role) {
                                if (table.sortAsc) table.sortAsc = false
                                else { table.sortRole = ""; table.sortAsc = true }
                            } else {
                                table.sortRole = modelData.role
                                table.sortAsc = true
                            }
                        }
                    }
                }
            }
        }
    }

    // ---------- filas ----------
    ListView {
        id: list
        anchors { top: header.bottom; left: parent.left; right: parent.right
                  bottom: footer.visible ? footer.top : parent.bottom }
        clip: true
        model: table.pageRows
        boundsBehavior: Flickable.StopAtBounds
        keyNavigationEnabled: false
        activeFocusOnTab: true
        C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }

        Keys.onUpPressed: table.moveSelection(-1)
        Keys.onDownPressed: table.moveSelection(1)
        Keys.onReturnPressed: if (table.currentRow >= 0) table.rowDoubleClicked(table.currentRow)

        delegate: Rectangle {
            id: rowItem
            readonly property int src: modelData
            readonly property var rowData: table.rows[src] || ({})
            readonly property bool selected: table.currentRow === src
            width: list.width
            height: table.rowHeight
            color: selected ? T.selected : (rowMouse.containsMouse ? T.subtle : "transparent")
            Behavior on color { ColorAnimation { duration: 90 } }

            Rectangle {
                visible: rowItem.selected
                width: 3; radius: 1.5
                anchors { left: parent.left; top: parent.top; bottom: parent.bottom
                          topMargin: 10; bottomMargin: 10 }
                color: T.accent
            }
            Rectangle {
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                height: 1
                color: T.border
            }

            MouseArea {
                id: rowMouse
                anchors.fill: parent
                hoverEnabled: true
                onClicked: {
                    list.forceActiveFocus()
                    table.currentRow = rowItem.src
                    table.rowClicked(rowItem.src)
                }
                onDoubleClicked: table.rowDoubleClicked(rowItem.src)
            }

            Row {
                anchors.fill: parent
                anchors.leftMargin: table.sidePad
                anchors.rightMargin: table.sidePad
                Repeater {
                    model: table.visibleColumns
                    delegate: Item {
                        id: cell
                        readonly property var col: modelData
                        readonly property bool firstCol: index === 0
                        width: table.colWidth(col)
                        height: table.rowHeight

                        // ----- badge -----
                        StatusBadge {
                            visible: cell.col.type === "badge"
                            anchors.verticalCenter: parent.verticalCenter
                            x: cell.col.align === "center" ? (parent.width - width) / 2
                             : cell.col.align === "right" ? parent.width - width - 10 : 10
                            readonly property var info: cell.col.type === "badge"
                                                        ? table.badgeInfo(cell.col, rowItem.rowData)
                                                        : ["", "info"]
                            text: info[0]
                            kind: info[1]
                        }

                        // ----- acciones -----
                        Row {
                            visible: cell.col.type === "actions"
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.right: cell.col.align === "left" ? undefined : parent.right
                            anchors.rightMargin: 6
                            x: cell.col.align === "left" ? 6 : 0
                            spacing: 2
                            Repeater {
                                model: cell.col.type === "actions" ? table.actionsOf(cell.col) : []
                                delegate: IconButton {
                                    iconName: modelData.icon
                                    tip: modelData.tip
                                    variant: modelData.danger ? "danger" : "ghost"
                                    iconColor: modelData.danger
                                               ? (rowItem.selected || hovered ? T.danger : T.textSec)
                                               : (rowItem.selected ? T.accent : T.textSec)
                                    onClicked: {
                                        table.currentRow = rowItem.src
                                        table.actionClicked(rowItem.src, modelData.act)
                                    }
                                }
                            }
                        }

                        // ----- producto (miniatura + nombre) / miniatura sola -----
                        Row {
                            visible: cell.col.type === "product" || cell.col.type === "thumb"
                            anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
                            spacing: 12
                            ProductThumbnail {
                                width: Theme.thumbTable
                                height: Theme.thumbTable
                                anchors.verticalCenter: parent.verticalCenter
                                source: cell.col.type === "product" || cell.col.type === "thumb"
                                        ? String(rowItem.rowData[cell.col.imageRole || "image"] || "") : ""
                                placeholderIcon: cell.col.placeholderIcon || "utensils"
                            }
                            Column {
                                visible: cell.col.type === "product"
                                anchors.verticalCenter: parent.verticalCenter
                                width: cell.width - Theme.thumbTable - 32
                                spacing: 2
                                Text {
                                    width: parent.width
                                    text: String(rowItem.rowData[cell.col.role] || "")
                                    font.pixelSize: Theme.fontBody
                                    font.weight: Font.DemiBold
                                    color: T.text
                                    elide: Text.ElideRight
                                }
                                Text {
                                    width: parent.width
                                    visible: (cell.col.subRole || "").length > 0
                                             && String(rowItem.rowData[cell.col.subRole] || "").length > 0
                                    text: String(rowItem.rowData[cell.col.subRole || ""] || "")
                                    font.pixelSize: Theme.fontSmall
                                    color: T.textSec
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        // ----- texto -----
                        Text {
                            visible: !cell.col.type || cell.col.type === "" || cell.col.type === "text"
                            anchors { left: parent.left; right: parent.right; leftMargin: 10; rightMargin: 10
                                      verticalCenter: parent.verticalCenter }
                            text: visible ? table.format(cell.col, rowItem.rowData) : ""
                            font.pixelSize: Theme.fontBody
                            font.weight: cell.firstCol ? Font.DemiBold : Font.Normal
                            color: cell.col.role === "estado" || cell.col.role === "severity"
                                   ? table.statusColor(String(rowItem.rowData[cell.col.role]))
                                   : (cell.firstCol ? T.text : T.navText)
                            horizontalAlignment: cell.col.align === "right" ? Text.AlignRight
                                 : cell.col.align === "center" ? Text.AlignHCenter : Text.AlignLeft
                            elide: Text.ElideRight
                        }
                    }
                }
            }
        }
    }

    // ---------- estado vacío integrado ----------
    EmptyState {
        anchors.centerIn: list
        anchors.verticalCenterOffset: -10
        width: Math.min(340, table.width - 40)
        visible: table.count === 0 && table.emptyTitle.length > 0
        iconName: table.emptyIcon
        title: table.emptyTitle
        detail: table.emptyDetail
    }

    // ---------- paginación ----------
    Item {
        id: footer
        visible: table.showFooter
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: visible ? 48 : 0
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 10
            spacing: 8
            Text {
                Layout.fillWidth: true
                text: "Mostrando " + (table.page * table.pageSize + 1) + "–"
                      + Math.min(table.order.length, (table.page + 1) * table.pageSize)
                      + " de " + table.order.length
                font.pixelSize: Theme.fontSmall
                color: T.textSec
                elide: Text.ElideRight
            }
            IconButton {
                variant: "outline"
                iconName: "chevron-left"
                tip: "Página anterior"
                enabled: table.page > 0
                onClicked: table.page = Math.max(0, table.page - 1)
            }
            Text {
                text: "Página " + (table.page + 1) + " de " + table.pageCount
                font.pixelSize: Theme.fontSmall
                font.weight: Font.Medium
                color: T.navText
            }
            IconButton {
                variant: "outline"
                iconName: "chevron-right"
                tip: "Página siguiente"
                enabled: table.page < table.pageCount - 1
                onClicked: table.page = Math.min(table.pageCount - 1, table.page + 1)
            }
        }
    }

    // ---------- utilidades ----------
    function moveSelection(step) {
        if (pageRows.length === 0) return
        var pos = pageRows.indexOf(currentRow)
        pos = pos < 0 ? 0 : Math.max(0, Math.min(pageRows.length - 1, pos + step))
        currentRow = pageRows[pos]
        list.positionViewAtIndex(pos, ListView.Contain)
        rowClicked(currentRow)
    }
    function actionsOf(col) {
        var defs = {
            "edit": { act: "edit", icon: "pencil", tip: "Editar" },
            "delete": { act: "delete", icon: "trash-2", tip: "Eliminar", danger: true },
            "points": { act: "points", icon: "star", tip: "Puntos e historial" },
            "restore": { act: "restore", icon: "rotate-ccw", tip: "Restaurar" },
            "view": { act: "view", icon: "eye", tip: "Ver detalle" },
            "print": { act: "print", icon: "printer", tip: "Imprimir" }
        }
        var list = col.acts || (col.act ? [col.act] : [])
        var out = []
        for (var i = 0; i < list.length; i++) {
            var a = list[i]
            if (typeof a === "string") out.push(defs[a] || { act: a, icon: "circle-dot", tip: a })
            else out.push(a)
        }
        return out
    }
    function badgeInfo(col, row) {
        var v = row ? row[col.role] : ""
        if (col.badges) {
            var key = String(v)
            if (col.badges[key] !== undefined) return col.badges[key]
        }
        var s = String(v === undefined || v === null ? "" : v).toLowerCase()
        if (s === "true" || s === "1") return ["Sí", "success"]
        if (s === "false" || s === "0" || s === "") return ["No", "neutral"]
        var kind = "info"
        if (s === "entrada" || s === "comprada" || s === "comprado") kind = "success"
        else if (s.indexOf("bajo") >= 0 || s.indexOf("por caducar") >= 0
                 || s.indexOf("por_caducar") >= 0 || s === "ajuste") kind = "warning"
        else if (s.indexOf("agotado") >= 0 || s.indexOf("vencido") >= 0
                 || s === "merma") kind = "danger"
        else if (s === "salida" || s === "venta") kind = "neutral"
        var label = s.replace(/_/g, " ")
        label = label.charAt(0).toUpperCase() + label.slice(1)
        return [label, kind]
    }
    function format(col, row) {
        var v = row ? row[col.role] : ""
        if (v === undefined || v === null) v = ""
        if (col.fmt === "money") return Bridge.money(Number(v))
        if (col.fmt === "qty") return Number(v).toLocaleString(Qt.locale(), "f", 3).replace(/\.?0+$/, "")
        if (col.fmt === "int") return Number(v).toLocaleString(Qt.locale(), "f", 0)
        return String(v)
    }
    function statusColor(status) {
        var s = String(status).toLowerCase()
        if (s.indexOf("agotado") >= 0 || s.indexOf("vencido") >= 0) return T.danger
        if (s.indexOf("bajo") >= 0 || s.indexOf("por caducar") >= 0 || s.indexOf("por_caducar") >= 0) return T.warningText
        if (s.indexOf("normal") >= 0 || s.indexOf("vigente") >= 0 || s.indexOf("comprada") >= 0) return T.success
        return T.textSec
    }
}
