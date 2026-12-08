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
    property var selected: ({})          // modifier_id -> true
    property int selVersion: 0           // fuerza recálculo de bindings

    function eachOption(callback) {
        for (var gi = 0; gi < groupsModel.length; gi++) {
            var sections = groupsModel[gi].sections || []
            for (var si = 0; si < sections.length; si++) {
                var opts = sections[si].options || []
                for (var i = 0; i < opts.length; i++)
                    callback(sections[si], opts[i])
            }
        }
    }

    readonly property real extras: {
        void selVersion
        var total = 0
        for (var gi = 0; gi < groupsModel.length; gi++) {
            var sections = groupsModel[gi].sections || []
            for (var si = 0; si < sections.length; si++) {
                var opts = sections[si].options || []
                for (var i = 0; i < opts.length; i++)
                    if (selected[opts[i].id]) total += Number(opts[i].price_delta || 0)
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
                var count = 0
                var opts = sec.options || []
                for (var i = 0; i < opts.length; i++)
                    if (selected[opts[i].id]) count++
                if (count < need) return false
            }
        }
        return true
    }

    readonly property var quickComments: ["Sin picante", "Extra queso", "Salsa aparte",
                                          "Sin cebolla", "Bien cocido", "Para llevar"]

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
        selVersion++
        noteField.text = ""
        errorLabel.text = ""
        open()
    }

    function toggleOption(section, optId) {
        var sel = {}
        for (var k in selected) sel[k] = true
        var options = section.options || []
        var single = Number(section.max_select) === 1
        if (single) {
            var wasSelected = !!sel[optId]
            for (var i = 0; i < options.length; i++)
                delete sel[options[i].id]
            if (!wasSelected)
                sel[optId] = true
            else if (section.required || Number(section.min_select) > 0)
                sel[optId] = true           // obligatoria: no se deselecciona
        } else {
            if (sel[optId]) {
                delete sel[optId]
            } else {
                var limit = Number(section.max_select) || 0
                if (limit > 0) {
                    var count = 0
                    for (var j = 0; j < options.length; j++)
                        if (sel[options[j].id]) count++
                    var label = section.name || "esta sección"
                    if (count >= limit) {
                        errorLabel.text = "Máximo " + limit + " opción(es) en «" + label + "»."
                        return
                    }
                }
                sel[optId] = true
            }
        }
        selected = sel
        selVersion++
        errorLabel.text = ""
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
        var ids = []
        for (var k in selected) ids.push(Number(k))
        var r = Pos.add_to_cart_with_options(productId, ids, noteField.text.trim())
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
                            readonly property bool multi: Number(section.max_select) !== 1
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
                                             ? "Elige hasta " + sectionBlock.maxSel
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
                                    readonly property bool isSelected: {
                                        void dialog.selVersion
                                        return !!dialog.selected[modelData.id]
                                    }
                                    color: isSelected ? T.selected
                                           : optionMouse.containsMouse ? T.hover : T.surface
                                    border.width: isSelected ? 2 : 1
                                    border.color: isSelected ? T.accent : T.border

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 12
                                        anchors.rightMargin: 12
                                        spacing: 10

                                        // indicador (radio / casilla según la sección)
                                        Rectangle {
                                            width: 20; height: 20
                                            radius: sectionBlock.multi ? 5 : 10
                                            color: optionRow.isSelected ? T.accent : "transparent"
                                            border.width: 2
                                            border.color: optionRow.isSelected ? T.accent : T.borderStrong
                                            Behavior on color { ColorAnimation { duration: Theme.animFast } }
                                            Icon {
                                                anchors.centerIn: parent
                                                visible: optionRow.isSelected
                                                name: "check"
                                                size: 12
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
                                            text: Number(modelData.price_delta) !== 0
                                                  ? ((Number(modelData.price_delta) > 0 ? "+" : "−")
                                                     + Bridge.money(Math.abs(Number(modelData.price_delta))))
                                                  : "Incluida"
                                            font.pixelSize: Theme.fontBody
                                            font.weight: Font.DemiBold
                                            color: Number(modelData.price_delta) !== 0 ? T.text : T.textSec
                                        }
                                    }
                                    MouseArea {
                                        id: optionMouse
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: dialog.toggleOption(sectionBlock.section, modelData.id)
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
