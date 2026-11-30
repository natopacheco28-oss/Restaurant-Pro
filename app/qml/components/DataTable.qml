import QtQuick
import QtQuick.Controls as C

/*
 * Tabla profesional sobre ListView.
 * columns: [{title, role, w (peso), fmt: ""|"money"|"qty"|"int", align,
 *            type: ""|"badge"|"actions", act: "edit"|"delete"}]
 * Señales: rowClicked(index), rowDoubleClicked(index),
 *          actionClicked(index, act)
 */
ListView {
    id: list
    property var columns: []
    property int rowHeight: 42
    property int currentRow: -1
    signal rowClicked(int index)
    signal rowDoubleClicked(int index)
    signal actionClicked(int index, string act)

    clip: true
    spacing: 0
    boundsBehavior: Flickable.StopAtBounds
    C.ScrollBar.vertical: C.ScrollBar {}

    header: Rectangle {
        z: 2
        width: list.width
        height: 38
        color: T.bg
        Row {
            anchors.fill: parent
            Repeater {
                model: list.columns
                delegate: Item {
                    width: list.width * modelData.w / list.totalWeight()
                    height: 38
                    Text {
                        anchors { left: parent.left; right: parent.right; margins: 10; verticalCenter: parent.verticalCenter }
                        text: modelData.title
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        color: T.textSec
                        horizontalAlignment: modelData.align === "right" ? Text.AlignRight : Text.AlignLeft
                        elide: Text.ElideRight
                    }
                    Rectangle { width: 1; height: parent.height; color: T.border; anchors.right: parent.right; visible: index < list.columns.length - 1; opacity: 0.4 }
                }
            }
        }
        Rectangle { width: parent.width; height: 1; color: T.border; anchors.bottom: parent.bottom }
    }

    delegate: Rectangle {
        id: rowItem
        // `model`/`index` de la FILA se sombra dentro del Repeater de
        // columnas: se anclan aquí para que las celdas lean la fila correcta.
        readonly property int rowIndex: index
        readonly property var rowModel: model
        width: list.width
        height: list.rowHeight
        color: rowIndex === list.currentRow ? Qt.rgba(0.145, 0.388, 0.921, 0.14)
             : (rowIndex % 2 === 1 ? T.rowAlt : "transparent")
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            onClicked: { list.currentRow = rowItem.rowIndex; list.rowClicked(rowItem.rowIndex) }
            onDoubleClicked: list.rowDoubleClicked(rowItem.rowIndex)
        }
        Row {
            anchors.fill: parent
            Repeater {
                model: list.columns
                delegate: Item {
                    width: list.width * modelData.w / list.totalWeight()
                    height: list.rowHeight
                    Rectangle { width: 1; height: parent.height; color: T.border; anchors.right: parent.right; visible: index < list.columns.length - 1; opacity: 0.25 }

                    // celda badge (estado semántico)
                    Item {
                        visible: modelData.type === "badge"
                        anchors.fill: parent
                        Badge {
                            id: badgeCell
                            anchors.centerIn: parent
                            property string kindValue: {
                                var s = String(rowItem.rowModel[modelData.role]).toLowerCase()
                                if (s === "true" || s === "1") return "success"
                                if (s === "entrada" || s === "comprada" || s === "comprado")
                                    return "success"
                                if (s.indexOf("bajo") >= 0 || s.indexOf("por caducar") >= 0
                                        || s.indexOf("por_caducar") >= 0 || s === "ajuste")
                                    return "warning"
                                if (s.indexOf("agotado") >= 0 || s.indexOf("vencido") >= 0
                                        || s === "merma") return "danger"
                                return "info"
                            }
                            text: {
                                var v = rowItem.rowModel[modelData.role]
                                var s = String(v).toLowerCase()
                                if (s === "true" || s === "1") return "Sí"
                                if (s === "false" || s === "0" || s === "") return "No"
                                s = s.replace(/_/g, " ")
                                if (s === "entrada" || s === "salida" || s === "merma"
                                        || s === "ajuste" || s === "venta")
                                    return s.charAt(0).toUpperCase() + s.slice(1)
                                return s
                            }
                            kind: badgeCell.kindValue
                        }
                    }

                    // celda de acciones (editar / eliminar / puntos)
                    Row {
                        visible: modelData.type === "actions"
                        anchors.centerIn: parent
                        spacing: 2
                        IconButton {
                            width: 26; height: 26
                            visible: modelData.act === "edit"
                            glyph: "✎"; tip: "Editar"
                            glyphColor: list.currentRow === rowItem.rowIndex ? T.accent : T.textSec
                            onClicked: list.actionClicked(rowItem.rowIndex, "edit")
                        }
                        IconButton {
                            width: 26; height: 26
                            visible: modelData.act === "delete"
                            glyph: "🗑"; tip: "Eliminar"
                            glyphColor: list.currentRow === rowItem.rowIndex ? T.danger : T.textSec
                            onClicked: list.actionClicked(rowItem.rowIndex, "delete")
                        }
                        IconButton {
                            width: 26; height: 26
                            visible: modelData.act === "points"
                            glyph: "★"; tip: "Puntos e historial"
                            glyphColor: list.currentRow === rowItem.rowIndex ? T.accent : T.textSec
                            onClicked: list.actionClicked(rowItem.rowIndex, "points")
                        }
                    }

                    Text {
                        visible: modelData.type !== "badge" && modelData.type !== "actions"
                        anchors { left: parent.left; right: parent.right; margins: 10; verticalCenter: parent.verticalCenter }
                        text: list.format(modelData, rowItem.rowModel)
                        font.pixelSize: 13
                        color: modelData.role === "estado" || modelData.role === "severity"
                               ? list.statusColor(String(rowItem.rowModel[modelData.role])) : T.text
                        font.weight: index === 0 ? Font.DemiBold : Font.Normal
                        horizontalAlignment: modelData.align === "right" ? Text.AlignRight
                             : modelData.align === "center" ? Text.AlignHCenter : Text.AlignLeft
                        elide: Text.ElideRight
                    }
                }
            }
        }
        Rectangle { width: parent.width; height: 1; color: T.border; anchors.bottom: parent.bottom; opacity: 0.4 }
    }

    function totalWeight() {
        var sum = 0
        for (var i = 0; i < columns.length; i++) sum += columns[i].w
        return sum || 1
    }
    function format(col, modelRow) {
        // IMPORTANTE: leer de `modelRow` (la fila anclada), no de `model`
        // que queda sombreado por el Repeater de columnas.
        var v = modelRow ? modelRow[col.role] : ""
        if (v === undefined || v === null) v = ""
        if (col.fmt === "money") return Bridge.money(Number(v))
        if (col.fmt === "qty") return Number(v).toLocaleString(Qt.locale(), "f", 3).replace(/\.?0+$/, "")
        if (col.fmt === "int") return Number(v).toLocaleString()
        return String(v)
    }
    function statusColor(status) {
        var s = String(status).toLowerCase()
        if (s.indexOf("agotado") >= 0 || s.indexOf("vencido") >= 0) return T.danger
        if (s.indexOf("bajo") >= 0 || s.indexOf("por caducar") >= 0 || s.indexOf("por_caducar") >= 0) return T.warning
        if (s.indexOf("normal") >= 0 || s.indexOf("vigente") >= 0 || s.indexOf("comprada") >= 0) return T.success
        return T.textSec
    }
}
