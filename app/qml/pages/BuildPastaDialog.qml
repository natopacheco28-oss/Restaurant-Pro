import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * «Arma tu pasta» (y cualquier producto con modificadores).
 *
 * Recibe el producto, pide sus grupos al puente (Pos.product_modifier_options),
 * pinta una sección por cada sección de cada grupo y calcula el total en vivo.
 * Al confirmar, Pos.add_to_cart_with_options valida y agrega la partida.
 *
 * Cada insumo se elige por UNIDADES («− 1 +»): 1 fettuccine, 2 fettuccine…
 * Al abrir, cada sección limitada trae 1 unidad del primer insumo (lo normal
 * es armar la pasta con 1 de cada uno). El precio por unidad solo se muestra
 * si el insumo tiene un costo extra configurado.
 *
 * Cada grupo puede tener secciones con sus propias reglas (mínimo/máximo/
 * obligatorio). Los grupos sin secciones se muestran con las reglas del
 * propio grupo.
 */
DialogWindow {
    id: dialog
    preferredWidth: 520
    standardButtons: C.Dialog.NoButton

    property int productId: 0
    property var productData: ({})
    property var groupsModel: []
    property var selected: ({})          // modifier_id -> unidades
    property int selVersion: 0           // fuerza recálculo de bindings
    readonly property bool isBuildPasta:
        String(productData.name || "").trim().toLowerCase() === "arma tu pasta"

    // Unidades elegidas de una opción (0 = no elegida).
    function qtyOf(optId) {
        void selVersion
        return Number(selected[optId] || 0)
    }

    // Total de unidades elegidas en una sección.
    function sectionUnits(section) {
        void selVersion
        var total = 0
        var opts = section.options || []
        for (var i = 0; i < opts.length; i++)
            total += Number(selected[opts[i].id] || 0)
        return total
    }

    readonly property int includedUnits: {
        void selVersion
        if (!isBuildPasta) return 0
        var count = 0
        for (var gi = 0; gi < groupsModel.length; gi++) {
            var sections = groupsModel[gi].sections || []
            for (var si = 0; si < sections.length; si++) {
                var opts = sections[si].options || []
                for (var i = 0; i < opts.length; i++) {
                    var qty = Number(selected[opts[i].id] || 0)
                    if (qty > 0 && Number(opts[i].price_delta || 0) <= 0)
                        count += qty
                }
            }
        }
        return count
    }
    readonly property int additionalUnits: Math.max(0, includedUnits - 4)

    readonly property real extras: {
        void selVersion
        var total = 0
        for (var gi = 0; gi < groupsModel.length; gi++) {
            var sections = groupsModel[gi].sections || []
            for (var si = 0; si < sections.length; si++) {
                var opts = sections[si].options || []
                for (var i = 0; i < opts.length; i++) {
                    var qty = Number(selected[opts[i].id] || 0)
                    var delta = Number(opts[i].price_delta || 0)
                    if (qty > 0 && (!isBuildPasta || delta > 0))
                        total += qty * delta
                }
            }
        }
        return Math.round(total * 100) / 100
    }
    readonly property real unitPrice: Number(productData.price || 0) + extras

    // ¿Se cumplen los mínimos de todas las secciones obligatorias?
    readonly property bool selectionValid: {
        void selVersion
        for (var gi = 0; gi < groupsModel.length; gi++) {
            var sections = groupsModel[gi].sections || []
            for (var si = 0; si < sections.length; si++) {
                var sec = sections[si]
                var need = Math.max(sec.required ? 1 : 0, Number(sec.min_select || 0))
                if (need <= 0) continue
                if (sectionUnits(sec) < need) return false
            }
        }
        return true
    }

    readonly property var quickComments: ["Sin picante", "Extra queso", "Salsa aparte",
                                          "Sin cebolla", "Bien cocido", "Para llevar"]

    // 1 unidad del primer insumo de cada sección con límite (lo normal).
    function preselectDefaults() {
        var sel = {}
        for (var gi = 0; gi < groupsModel.length; gi++) {
            var sections = groupsModel[gi].sections || []
            for (var si = 0; si < sections.length; si++) {
                var sec = sections[si]
                var opts = sec.options || []
                if (Number(sec.max_select) > 0 && opts.length > 0)
                    sel[opts[0].id] = 1
            }
        }
        if (isBuildPasta) sel = ({})
        selected = sel
        selVersion++
    }

    function openFor(pid) {
        var r = Pos.product_modifier_options(pid)
        if (!r.ok) {
            Bridge.notify("No disponible", r.message || "No se pudo cargar.", "warning")
            return
        }
        productId = pid
        productData = r.product || {}
        groupsModel = r.groups || []
        selected = ({})
        preselectDefaults()
        noteField.text = ""
        errorLabel.text = ""
        open()
    }

    // Cambia las unidades de una opción (delta = +1 / −1).
    function changeQty(section, optId, delta) {
        var sel = {}
        for (var k in selected) sel[k] = Number(selected[k])
        var next = Number(sel[optId] || 0) + delta
        if (next < 0) return
        if (next > 99) next = 99
        var limit = Number(section.max_select) || 0
        if (next > 0 && limit > 0) {
            var others = 0
            var opts = section.options || []
            for (var i = 0; i < opts.length; i++) {
                if (Number(opts[i].id) === Number(optId)) continue
                others += Number(sel[opts[i].id] || 0)
            }
            if (others + next > limit) {
                var label = section.name || "esta sección"
                errorLabel.text = "Máximo " + limit + " unidad(es) en «" + label + "»."
                return
            }
        }
        if (next === 0) delete sel[optId]
        else sel[optId] = next
        selected = sel
        selVersion++
        errorLabel.text = ""
    }

    // Tocar el nombre elige la opción con 1 unidad. En secciones de una sola
    // elección (máximo 1) reemplaza la que estaba.
    function chooseOption(section, optId) {
        if (Number(section.max_select) === 1) {
            var sel = {}
            for (var k in selected) sel[k] = Number(selected[k])
            var opts = section.options || []
            for (var i = 0; i < opts.length; i++) delete sel[opts[i].id]
            sel[optId] = 1
            selected = sel
            selVersion++
            errorLabel.text = ""
        } else if (Number(selected[optId] || 0) === 0) {
            changeQty(section, optId, 1)
        }
    }

    function addComment(text) {
        var cur = noteField.text.trim()
        var parts = cur.length > 0 ? cur.split(",").map(function (p) { return p.trim() }) : []
        for (var i = 0; i < parts.length; i++)
            if (parts[i].toLowerCase() === text.toLowerCase()) return  // ya está
        parts.push(text)
        noteField.text = parts.join(", ")
    }

    function confirmAdd() {
        var chosen = {}
        for (var k in selected) {
            var qty = Number(selected[k])
            if (qty > 0) chosen[k] = qty
        }
        var r = Pos.add_to_cart_with_options(productId, chosen, noteField.text.trim())
        if (r.ok) {
            dialog.close()
        } else {
            errorLabel.text = r.message || "Revisa tu selección."
        }
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        // ── encabezado ──
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ProductThumbnail {
                Layout.preferredWidth: 64
                Layout.preferredHeight: 64
                source: dialog.productData.image || ""
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    Layout.fillWidth: true
                    text: dialog.productData.name || ""
                    font.pixelSize: Theme.fontSubtitle
                    font.weight: Font.DemiBold
                    color: T.text
                    wrapMode: Text.WordWrap
                }
                Text {
                    text: "Precio base: " + Bridge.money(Number(dialog.productData.price || 0))
                    font.pixelSize: Theme.fontSmall
                    color: T.textSec
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

        Text {
            Layout.fillWidth: true
            text: dialog.isBuildPasta
                  ? "Arma tu combinación. Incluye 4 opciones; las adicionales no tienen costo. Las opciones premium se cobran aparte."
                  : "Elige las unidades de cada opción: toca el nombre o usa los botones − y +. Al abrir se selecciona la primera opción de cada sección limitada."
            font.pixelSize: Theme.fontSmall
            color: T.textSec
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            visible: dialog.isBuildPasta
            spacing: 8
            StatusBadge {
                kind: "neutral"
                text: "Incluidas: " + Math.min(dialog.includedUnits, 4) + " / 4"
            }
            Text {
                Layout.fillWidth: true
                text: dialog.additionalUnits > 0
                      ? dialog.additionalUnits + " adicional(es) sin costo"
                      : "Las opciones adicionales también son gratis"
                font.pixelSize: Theme.fontSmall
                color: T.textSec
            }
        }

        // ── secciones de opciones ──
        C.ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 220
            clip: true
            contentWidth: availableWidth

            ColumnLayout {
                width: parent.width
                spacing: 14

                Repeater {
                    model: dialog.groupsModel
                    delegate: ColumnLayout {
                        id: groupBlock
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 14

                        Repeater {
                        model: groupBlock.modelData.sections || []
                        delegate: ColumnLayout {
                            id: sectionBlock
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 6

                            readonly property var section: modelData
                            readonly property int maxSel: Number(section.max_select) || 0
                            readonly property bool requiredSection:
                                section.required || Number(section.min_select) > 0
                            readonly property string headerText:
                                section.name.length > 0 ? section.name
                                : (dialog.groupsModel.length === 1 ? "Opciones" : "")

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                visible: sectionBlock.headerText.length > 0
                                        || sectionBlock.requiredSection
                                        || sectionBlock.maxSel > 0
                                Text {
                                    visible: sectionBlock.headerText.length > 0
                                    text: sectionBlock.headerText
                                    font.pixelSize: Theme.fontBody
                                    font.weight: Font.DemiBold
                                    color: T.text
                                }
                                StatusBadge {
                                    kind: sectionBlock.requiredSection ? "warning" : "neutral"
                                    text: sectionBlock.requiredSection
                                          ? "Obligatorio"
                                          : (sectionBlock.maxSel > 0
                                             ? "Hasta " + sectionBlock.maxSel + " unidad(es)"
                                             : "Opcional")
                                }
                                Item { Layout.fillWidth: true }
                            }

                            Repeater {
                                model: sectionBlock.section.options
                                delegate: Rectangle {
                                    id: optionRow
                                    required property var modelData
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 44
                                    radius: 8
                                    readonly property int qty: dialog.qtyOf(modelData.id)
                                    readonly property bool isSelected: qty > 0
                                    readonly property real extra: Number(modelData.price_delta || 0)
                                    color: isSelected ? T.selected
                                           : optionMouse.containsMouse ? T.hover : T.surface
                                    border.width: isSelected ? 2 : 1
                                    border.color: isSelected ? T.accent : T.border

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 4
                                        anchors.rightMargin: 8
                                        spacing: 8

                                        // nombre + costo extra (toca para elegir 1)
                                        Item {
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true

                                            RowLayout {
                                                anchors.fill: parent
                                                anchors.leftMargin: 8
                                                spacing: 8
                                                // Marca de selección: indica que el insumo ya está elegido.
                                                Rectangle {
                                                    Layout.preferredWidth: 18
                                                    Layout.preferredHeight: 18
                                                    Layout.alignment: Qt.AlignVCenter
                                                    radius: 9
                                                    color: optionRow.isSelected ? T.accent : "transparent"
                                                    border.width: 1
                                                    border.color: optionRow.isSelected ? T.accent : T.borderStrong
                                                    Text {
                                                        anchors.centerIn: parent
                                                        visible: optionRow.isSelected
                                                        text: "✓"
                                                        font.pixelSize: 12
                                                        color: T.white
                                                    }
                                                }
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: modelData.name
                                                    font.pixelSize: Theme.fontBody
                                                    color: T.text
                                                    elide: Text.ElideRight
                                                }
                                                Text {
                                                    visible: optionRow.extra !== 0
                                                    text: (optionRow.extra > 0 ? "+" : "−")
                                                          + Bridge.money(Math.abs(optionRow.extra))
                                                    font.pixelSize: Theme.fontSmall
                                                    font.weight: Font.DemiBold
                                                    color: T.textSec
                                                }
                                            }

                                            MouseArea {
                                                id: optionMouse
                                                anchors.fill: parent
                                                hoverEnabled: true
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: dialog.chooseOption(sectionBlock.section,
                                                                               modelData.id)
                                            }
                                        }

                                        // selector de unidades: − 1 +
                                        // (los tamaños van con Layout.* porque dentro de
                                        // un RowLayout la propiedad width se ignora)
                                        RowLayout {
                                            spacing: 0
                                            Layout.alignment: Qt.AlignVCenter

                                            Rectangle {
                                                Layout.preferredWidth: 26
                                                Layout.preferredHeight: 26
                                                radius: 6
                                                color: minusMouse.containsMouse && optionRow.qty > 0
                                                       ? T.hover : T.subtle
                                                border.width: 1
                                                border.color: T.border
                                                Text {
                                                    anchors.centerIn: parent
                                                    text: "−"
                                                    font.pixelSize: Theme.fontBody
                                                    color: optionRow.qty > 0 ? T.text : T.textSec
                                                }
                                                MouseArea {
                                                    id: minusMouse
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: dialog.changeQty(sectionBlock.section,
                                                                                modelData.id, -1)
                                                }
                                            }
                                            Text {
                                                Layout.preferredWidth: 34
                                                Layout.preferredHeight: 26
                                                verticalAlignment: Text.AlignVCenter
                                                horizontalAlignment: Text.AlignHCenter
                                                text: optionRow.qty
                                                font.pixelSize: Theme.fontBody
                                                font.weight: optionRow.qty > 0 ? Font.DemiBold : Font.Normal
                                                color: optionRow.qty > 0 ? T.text : T.textSec
                                            }
                                            Rectangle {
                                                Layout.preferredWidth: 26
                                                Layout.preferredHeight: 26
                                                radius: 6
                                                color: plusMouse.containsMouse ? T.hover : T.subtle
                                                border.width: 1
                                                border.color: T.border
                                                Text {
                                                    anchors.centerIn: parent
                                                    text: "+"
                                                    font.pixelSize: Theme.fontBody
                                                    color: T.text
                                                }
                                                MouseArea {
                                                    id: plusMouse
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: dialog.changeQty(sectionBlock.section,
                                                                                modelData.id, 1)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                        }
                    }
                }
            }
        }

        // ── comentario + chips rápidos ──
        Text { text: "Comentario para cocina (opcional)"; font.pixelSize: Theme.fontSmall; color: T.textSec }
        Field {
            id: noteField
            Layout.fillWidth: true
            placeholderOverride: "Ej. sin cebolla, salsa aparte…"
        }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: dialog.quickComments
                delegate: Rectangle {
                    id: chip
                    required property string modelData
                    width: chipText.implicitWidth + 20
                    height: 26
                    radius: 13
                    color: chipMouse.containsMouse ? T.selected : T.subtle
                    border.width: 1
                    border.color: T.border
                    Text {
                        id: chipText
                        anchors.centerIn: parent
                        text: modelData
                        font.pixelSize: Theme.fontSmall
                        color: T.text
                    }
                    MouseArea {
                        id: chipMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: dialog.addComment(modelData)
                    }
                }
            }
        }

        Text {
            id: errorLabel
            Layout.fillWidth: true
            visible: text.length > 0
            text: ""
            color: T.danger
            font.pixelSize: Theme.fontSmall
            wrapMode: Text.WordWrap
        }

        // ── acciones ──
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            SecondaryButton { text: "Cancelar"; onClicked: dialog.close() }
            Item { Layout.fillWidth: true }
            ColumnLayout {
                spacing: 0
                Text {
                    Layout.alignment: Qt.AlignRight
                    text: "Total"
                    font.pixelSize: Theme.fontSmall
                    color: T.textSec
                }
                Text {
                    Layout.alignment: Qt.AlignRight
                    text: Bridge.money(dialog.unitPrice)
                    font.pixelSize: Theme.fontSubtitle
                    font.weight: Font.Bold
                    color: T.text
                }
            }
            PrimaryButton {
                id: addButton
                text: "Agregar"
                iconName: "check"
                enabled: dialog.selectionValid
                onClicked: dialog.confirmAdd()
            }
        }
    }
}
