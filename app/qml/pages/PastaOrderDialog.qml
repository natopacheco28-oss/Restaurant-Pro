import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

C.Dialog {
    id: dlg
    modal: true
    anchors.centerIn: C.Overlay.overlay
    width: Math.min(720, parent ? parent.width - 28 : 720)
    height: Math.min(790, parent ? parent.height - 28 : 790)
    padding: 18
    title: "Arma tu pasta"
    standardButtons: C.Dialog.NoButton

    signal chargePastaRequested()
    signal editOptionsRequested()

    property int productId: 0
    property var productData: ({})
    property var categories: []
    property var selected: ({})
    property int expandedIndex: 0
    property string errorText: ""

    function openFor(pid) {
        var result = Pos.pasta_options(pid)
        if (!result.ok) {
            Bridge.notify("No disponible", result.message || "No se pudo cargar el menú.", "warning")
            return
        }
        productId = pid
        productData = result.product || {}
        categories = result.categories || []
        selected = ({})
        expandedIndex = categories.length ? 0 : -1
        errorText = ""
        noteField.text = ""
        open()
    }

    function selectedCount(category) {
        var n = 0
        var options = category.options || []
        for (var i = 0; i < options.length; i++)
            if (Number(selected[options[i].id] || 0) > 0) n++
        return n
    }

    function summary(category) {
        var parts = []
        var options = category.options || []
        for (var i = 0; i < options.length; i++) {
            var qty = Number(selected[options[i].id] || 0)
            if (qty > 0) parts.push((qty > 1 ? qty + " × " : "") + options[i].name)
        }
        return parts.length ? parts.join(", ") : (category.required ? "Pendiente" : "Opcional")
    }

    function categoryMin(category) {
        return Number(category.min_select !== undefined ? category.min_select : (category.required ? 1 : 0))
    }

    function categoryMax(category) {
        return Number(category.max_select !== undefined ? category.max_select : (category.selection_mode === "single" ? 1 : 0))
    }

    function toggleOption(category, option) {
        var next = ({})
        for (var key in selected) next[key] = selected[key]
        var current = Number(next[option.id] || 0)
        if (current > 0) {
            delete next[option.id]
        } else {
            var max = categoryMax(category)
            if (category.selection_mode === "single") {
                var opts = category.options || []
                for (var i = 0; i < opts.length; i++) delete next[opts[i].id]
            } else if (max > 0 && selectedCount(category) >= max) {
                errorText = "Esta categoría permite como máximo " + max + " selección(es)."
                return
            }
            next[option.id] = 1
        }
        selected = next
        errorText = ""
        if (category.selection_mode === "single" && Number(selected[option.id] || 0) > 0)
            advanceCategory()
    }

    function setQuantity(optionId, quantity) {
        if (Number(selected[optionId] || 0) <= 0) return
        var next = ({})
        for (var key in selected) next[key] = selected[key]
        next[optionId] = Math.max(1, Math.min(99, Number(quantity || 1)))
        selected = next
    }

    function advanceCategory() {
        if (expandedIndex < 0 || expandedIndex >= categories.length) return
        var category = categories[expandedIndex]
        if (selectedCount(category) < categoryMin(category)) {
            errorText = "Selecciona al menos " + categoryMin(category) + " opción(es) en «" + category.name + "»."
            return
        }
        errorText = ""
        expandedIndex = expandedIndex < categories.length - 1 ? expandedIndex + 1 : -1
    }

    function openCategory(index) {
        expandedIndex = expandedIndex === index ? -1 : index
        errorText = ""
    }

    readonly property real extras: {
        var total = 0
        for (var i = 0; i < categories.length; i++) {
            var options = categories[i].options || []
            for (var j = 0; j < options.length; j++) {
                var qty = Number(selected[options[j].id] || 0)
                if (qty > 0) total += Number(options[j].price || 0) * qty
            }
        }
        return Math.round(total * 100) / 100
    }

    readonly property real total: Number(productData.price || 0) + extras

    readonly property bool valid: {
        for (var i = 0; i < categories.length; i++) {
            var category = categories[i]
            var count = selectedCount(category)
            var min = categoryMin(category)
            var max = categoryMax(category)
            if (count < min || (max > 0 && count > max)) return false
            if (category.selection_mode === "single" && count > 1) return false
        }
        return categories.length > 0
    }

    function submitPasta(chargeOnly) {
        if (chargeOnly && Pos.cart.count > 0) {
            errorText = "Para cobrar solo esta pasta, primero termina el ticket actual. Si deseas combinar productos, usa Agregar al carrito."
            return
        }
        if (!valid) {
            errorText = "Completa las selecciones obligatorias antes de continuar."
            return
        }
        var quantities = ({})
        for (var key in selected)
            if (Number(selected[key] || 0) > 0) quantities[key] = Number(selected[key])
        var result = Pos.add_to_cart_with_pasta(productId, quantities, noteField.text.trim())
        if (!result.ok) {
            errorText = result.message || "No se pudo agregar la pasta."
            return
        }
        close()
        if (chargeOnly) chargePastaRequested()
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ProductThumbnail {
                Layout.preferredWidth: 64
                Layout.preferredHeight: 64
                source: dlg.productData.image || ""
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    text: dlg.productData.name || "Arma tu pasta"
                    font.pixelSize: Theme.fontSubtitle
                    font.weight: Font.DemiBold
                    color: T.text
                }
                Text {
                    text: "Precio base: " + Bridge.money(Number(dlg.productData.price || 0))
                    font.pixelSize: Theme.fontSmall
                    color: T.textSec
                }
            }
            AppButton {
                variant: "secondary"
                iconName: "settings-2"
                text: "Editar opciones"
                onClicked: {
                    dlg.close()
                    dlg.editOptionsRequested()
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

        C.ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth

            ColumnLayout {
                width: parent.width
                spacing: 8

                Repeater {
                    model: dlg.categories

                    delegate: Rectangle {
                        id: categoryCard
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        radius: 10
                        color: T.surface
                        border.width: dlg.expandedIndex === index ? 2 : 1
                        border.color: dlg.expandedIndex === index ? T.accent : T.border

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 8

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 38
                                color: "transparent"
                                RowLayout {
                                    anchors.fill: parent
                                    spacing: 10
                                    Icon {
                                        name: dlg.expandedIndex === categoryCard.index ? "chevron-down" : "chevron-right"
                                        size: 18
                                        color: T.accent
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: (categoryCard.index + 1) + ". " + categoryCard.modelData.name
                                        font.pixelSize: Theme.fontBody
                                        font.weight: Font.DemiBold
                                        color: T.text
                                    }
                                    Text {
                                        Layout.maximumWidth: 300
                                        text: dlg.summary(categoryCard.modelData)
                                        font.pixelSize: Theme.fontSmall
                                        color: dlg.selectedCount(categoryCard.modelData) > 0 ? T.accent : T.textSec
                                        elide: Text.ElideRight
                                    }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: dlg.openCategory(categoryCard.index)
                                }
                            }

                            ColumnLayout {
                                visible: dlg.expandedIndex === categoryCard.index
                                Layout.fillWidth: true
                                spacing: 5

                                Repeater {
                                    model: categoryCard.modelData.options || []
                                    delegate: Rectangle {
                                        id: optionRow
                                        required property var modelData
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 48
                                        radius: 7
                                        property bool chosen: Number(dlg.selected[modelData.id] || 0) > 0
                                        color: chosen ? T.selected : T.subtle
                                        border.width: chosen ? 1.5 : 1
                                        border.color: chosen ? T.accent : T.border

                                        RowLayout {
                                            z: 1
                                            anchors.fill: parent
                                            anchors.leftMargin: 10
                                            anchors.rightMargin: 8
                                            spacing: 9

                                            Icon {
                                                name: optionRow.chosen
                                                      ? (categoryCard.modelData.selection_mode === "single" ? "circle-dot" : "square-check")
                                                      : (categoryCard.modelData.selection_mode === "single" ? "circle" : "square")
                                                size: 18
                                                color: optionRow.chosen ? T.accent : T.textSec
                                            }
                                            Text {
                                                Layout.fillWidth: true
                                                text: optionRow.modelData.name
                                                font.pixelSize: Theme.fontBody
                                                font.weight: optionRow.chosen ? Font.DemiBold : Font.Normal
                                                color: T.text
                                            }
                                            Text {
                                                text: Number(optionRow.modelData.price || 0) > 0
                                                      ? "+" + Bridge.money(Number(optionRow.modelData.price)) : "Incluido"
                                                font.pixelSize: Theme.fontSmall
                                                color: T.textSec
                                            }
                                            C.SpinBox {
                                                id: optionQty
                                                visible: categoryCard.modelData.selection_mode === "multiple" && optionRow.chosen
                                                Layout.preferredWidth: 88
                                                Layout.preferredHeight: 34
                                                from: 1; to: 99
                                                value: optionRow.chosen ? Number(dlg.selected[optionRow.modelData.id] || 1) : 1
                                                editable: true
                                                onValueModified: dlg.setQuantity(optionRow.modelData.id, value)
                                            }
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            z: 0
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: dlg.toggleOption(categoryCard.modelData, optionRow.modelData)
                                        }
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    visible: (categoryCard.modelData.options || []).length === 0
                                    text: "No hay opciones disponibles en esta categoría."
                                    color: T.textSec
                                    font.pixelSize: Theme.fontSmall
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        Layout.fillWidth: true
                                        text: "Elige " + (categoryCard.modelData.selection_mode === "single" ? "una opción." : "las opciones que quieras.")
                                        color: T.textSec
                                        font.pixelSize: Theme.fontSmall
                                    }
                                    AppButton {
                                        visible: categoryCard.modelData.selection_mode === "multiple"
                                        variant: "primary"
                                        size: "small"
                                        iconName: "arrow-right"
                                        text: "Siguiente"
                                        enabled: dlg.selectedCount(categoryCard.modelData) >= dlg.categoryMin(categoryCard.modelData)
                                        onClicked: dlg.advanceCategory()
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        C.TextField {
            id: noteField
            Layout.fillWidth: true
            placeholderText: "Nota para cocina (opcional)"
            color: T.text
            background: Rectangle {
                radius: 8
                color: T.fieldBg
                border.color: T.border
                border.width: 1
            }
        }

        Text {
            Layout.fillWidth: true
            visible: dlg.errorText.length > 0
            text: dlg.errorText
            color: T.danger
            font.pixelSize: Theme.fontSmall
            wrapMode: Text.WordWrap
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ColumnLayout {
                spacing: 1
                Text { text: "Base"; font.pixelSize: Theme.fontSmall; color: T.textSec }
                Text { text: Bridge.money(Number(dlg.productData.price || 0)); font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold; color: T.text }
            }
            ColumnLayout {
                spacing: 1
                Text { text: "Extras"; font.pixelSize: Theme.fontSmall; color: T.textSec }
                Text { text: Bridge.money(dlg.extras); font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold; color: T.text }
            }
            ColumnLayout {
                spacing: 1
                Text { text: "Total"; font.pixelSize: Theme.fontSmall; color: T.textSec }
                Text { text: Bridge.money(dlg.total); font.pixelSize: Theme.fontSubtitle; font.weight: Font.Bold; color: T.accent }
            }
            Item { Layout.fillWidth: true }
            AppButton {
                variant: "secondary"
                iconName: "wallet"
                text: "Cobrar solo la pasta"
                enabled: dlg.valid && Pos.cart.count === 0
                onClicked: dlg.submitPasta(true)
            }
            AppButton {
                variant: "primary"
                iconName: "shopping-cart"
                text: "Agregar al carrito"
                enabled: dlg.valid
                onClicked: dlg.submitPasta(false)
            }
        }
    }
}
