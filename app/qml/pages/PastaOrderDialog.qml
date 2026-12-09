import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

C.Dialog {
    id: dlg
    modal: true
    anchors.centerIn: C.Overlay.overlay
    width: Math.min(660, parent ? parent.width - 30 : 660)
    height: Math.min(740, parent ? parent.height - 30 : 740)
    padding: 18
    title: "Personaliza tu pasta"
    standardButtons: C.Dialog.NoButton

    property int productId: 0
    property var productData: ({})
    property var categories: []
    // option_id -> cantidad. Este diálogo es exclusivamente de selección de venta.
    // No consulta ni modifica Security.unlocked.
    property var selected: ({})
    property int expandedId: 0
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
        expandedId = categories.length ? categories[0].id : 0
        errorText = ""
        noteField.text = ""
        open()
    }

    function count(category) {
        var total = 0
        var options = category.options || []
        for (var i = 0; i < options.length; i++)
            if (Number(selected[options[i].id] || 0) > 0) total++
        return total
    }

    function categorySummary(category) {
        var parts = []
        var options = category.options || []
        for (var i = 0; i < options.length; i++) {
            var quantity = Number(selected[options[i].id] || 0)
            if (quantity > 0)
                parts.push((quantity > 1 ? quantity + " × " : "") + options[i].name)
        }
        return parts.join(", ")
    }

    function addOption(category, option, quantity) {
        if (!option) return
        var next = ({})
        for (var key in selected) next[key] = selected[key]

        // Categorías de elección única reemplazan la selección anterior.
        if (category.selection_mode === "single") {
            var options = category.options || []
            for (var i = 0; i < options.length; i++)
                delete next[options[i].id]
        }

        next[option.id] = Math.max(1, Math.min(99, Number(quantity || 1)))
        selected = next
        errorText = ""
    }

    readonly property real extras: {
        var amount = 0
        for (var i = 0; i < categories.length; i++) {
            var options = categories[i].options || []
            for (var j = 0; j < options.length; j++) {
                var quantity = Number(selected[options[j].id] || 0)
                if (quantity > 0)
                    amount += Number(options[j].price || 0) * quantity
            }
        }
        return Math.round(amount * 100) / 100
    }

    readonly property real total: Number(productData.price || 0) + extras

    readonly property bool valid: {
        for (var i = 0; i < categories.length; i++) {
            var category = categories[i]
            if (category.required && count(category) === 0)
                return false
            if (category.selection_mode === "single" && count(category) > 1)
                return false
        }
        return true
    }

    function confirmAdd() {
        var quantities = ({})
        for (var key in selected) {
            var quantity = Number(selected[key] || 0)
            if (quantity > 0) quantities[key] = quantity
        }
        var result = Pos.add_to_cart_with_pasta(productId, quantities, noteField.text.trim())
        if (result.ok) close()
        else errorText = result.message || "Revisa tu selección."
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            ProductThumbnail {
                Layout.preferredWidth: 58
                Layout.preferredHeight: 58
                source: dlg.productData.image || ""
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    text: dlg.productData.name || "Pasta"
                    font.pixelSize: Theme.fontSubtitle
                    font.weight: Font.DemiBold
                    color: T.text
                }
                Text {
                    text: "Precio base: " + Bridge.money(Number(dlg.productData.price || 0))
                    font.pixelSize: Theme.fontSmall
                    color: T.textSec
                }
                Text {
                    text: "Abre cada categoría y selecciona una opción y su cantidad."
                    font.pixelSize: Theme.fontSmall
                    color: T.textSec
                    wrapMode: Text.WordWrap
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
                        Layout.fillWidth: true
                        radius: 9
                        color: T.surface
                        border.width: 1
                        border.color: T.border
                        property bool expanded: dlg.expandedId === modelData.id

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 8

                            // Encabezado de acordeón: como un selector desplegable.
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: headerRow.implicitHeight
                                color: "transparent"

                                RowLayout {
                                    id: headerRow
                                    anchors.fill: parent
                                    spacing: 9

                                    Text {
                                        Layout.fillWidth: true
                                        text: categoryCard.modelData.name
                                        font.pixelSize: Theme.fontBody
                                        font.weight: Font.DemiBold
                                        color: T.text
                                    }

                                    Text {
                                        visible: dlg.count(categoryCard.modelData) > 0
                                        text: dlg.count(categoryCard.modelData) + " seleccionada(s)"
                                        font.pixelSize: Theme.fontSmall
                                        color: T.success
                                    }

                                    Icon {
                                        name: categoryCard.expanded ? "chevron-up" : "chevron-down"
                                        size: 18
                                        color: T.textSec
                                    }
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: dlg.expandedId = categoryCard.expanded ? 0 : categoryCard.modelData.id
                                }
                            }

                            Text {
                                Layout.fillWidth: true
                                visible: !categoryCard.expanded && dlg.categorySummary(categoryCard.modelData).length > 0
                                text: dlg.categorySummary(categoryCard.modelData)
                                font.pixelSize: Theme.fontSmall
                                color: T.accent
                                wrapMode: Text.WordWrap
                            }

                            ColumnLayout {
                                visible: categoryCard.expanded
                                Layout.fillWidth: true
                                spacing: 8

                                // Selector desplegable tipo Rufus con las opciones de esta categoría.
                                C.ComboBox {
                                    id: optionSelector
                                    Layout.fillWidth: true
                                    model: categoryCard.modelData.options || []
                                    textRole: "name"
                                    currentIndex: -1
                                    displayText: currentIndex < 0 ? "Selecciona " + categoryCard.modelData.name + "…" : currentText
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8

                                    Text {
                                        text: optionSelector.currentIndex >= 0
                                              ? (Number(categoryCard.modelData.options[optionSelector.currentIndex].price || 0) > 0
                                                 ? "+" + Bridge.money(Number(categoryCard.modelData.options[optionSelector.currentIndex].price)) + " por unidad"
                                                 : "Sin costo adicional")
                                              : "Elige una opción de la lista"
                                        Layout.fillWidth: true
                                        font.pixelSize: Theme.fontSmall
                                        color: T.textSec
                                        elide: Text.ElideRight
                                    }

                                    C.SpinBox {
                                        id: optionQuantity
                                        Layout.preferredWidth: 92
                                        Layout.preferredHeight: 38
                                        from: 1
                                        to: 99
                                        value: 1
                                        editable: true
                                    }

                                    AppButton {
                                        size: "small"
                                        variant: "primary"
                                        iconName: "plus"
                                        text: "Agregar"
                                        enabled: optionSelector.currentIndex >= 0
                                        onClicked: {
                                            dlg.addOption(
                                                categoryCard.modelData,
                                                categoryCard.modelData.options[optionSelector.currentIndex],
                                                optionQuantity.value
                                            )
                                            optionSelector.currentIndex = -1
                                            optionQuantity.value = 1
                                        }
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    visible: dlg.categorySummary(categoryCard.modelData).length > 0
                                    text: "Seleccionado: " + dlg.categorySummary(categoryCard.modelData)
                                    font.pixelSize: Theme.fontSmall
                                    color: T.success
                                    wrapMode: Text.WordWrap
                                }

                                Text {
                                    Layout.fillWidth: true
                                    visible: (categoryCard.modelData.options || []).length === 0
                                    text: "No hay opciones disponibles en esta categoría."
                                    font.pixelSize: Theme.fontSmall
                                    color: T.textSec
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
            ColumnLayout {
                spacing: 1
                Text { text: "Total"; font.pixelSize: Theme.fontSmall; color: T.textSec }
                Text {
                    text: Bridge.money(dlg.total)
                    font.pixelSize: Theme.fontSubtitle
                    font.weight: Font.Bold
                    color: T.text
                }
            }
            Item { Layout.fillWidth: true }
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dlg.close() }
            AppButton {
                variant: "primary"
                iconName: "check"
                text: "Agregar al ticket"
                enabled: dlg.valid
                onClicked: dlg.confirmAdd()
            }
        }
    }
}
