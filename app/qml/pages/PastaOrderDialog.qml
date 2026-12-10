import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

C.Dialog {
    id: dlg
    modal: true
    anchors.centerIn: C.Overlay.overlay
    width: Math.min(760, parent ? parent.width - 28 : 760)
    height: Math.min(720, parent ? parent.height - 28 : 720)
    padding: 18
    title: "Arma tu pasta"
    standardButtons: C.Dialog.NoButton

    signal chargePastaRequested()

    property int productId: 0
    property var productData: ({})
    property var categories: []
    property var selected: ({})
    property var optionalExtras: []
    property var extraRows: []
    property int activeIndex: 0
    property string errorText: ""

    ListModel { id: sugModel }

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
        optionalExtras = []
        activeIndex = categories.length ? 0 : -1
        errorText = ""
        noteField.text = ""
        searchField.text = ""
        loadExtraRows()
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
        return parts.length ? parts.join(", ") : "Opcional"
    }

    function loadExtraRows() {
        var rows = Pos.pasta_extras() || []
        var out = []
        for (var i = 0; i < rows.length; i++) {
            out.push({ id: i + 1, label: rows[i].name + " — " + Bridge.money(Number(rows[i].price || 0)),
                      text: rows[i].name, search: rows[i].name, price: Number(rows[i].price || 0) })
        }
        extraRows = out
    }

    function addExtra(name, price) {
        name = String(name || "").trim()
        price = Number(price || 0)
        if (!name || price < 0) return
        var next = optionalExtras.slice()
        next.push({ name: name, price: Math.round(price * 100) / 100 })
        optionalExtras = next
        errorText = ""
    }

    function removeExtra(index) {
        var next = optionalExtras.slice()
        if (index >= 0 && index < next.length) next.splice(index, 1)
        optionalExtras = next
    }

    function toggleOption(option) {
        var next = ({})
        for (var key in selected) next[key] = selected[key]
        var current = Number(next[option.id] || 0)
        if (current > 0) {
            delete next[option.id]
        } else {
            next[option.id] = 1
        }
        selected = next
        errorText = ""
        rebuildSuggestions()
    }

    function setQuantity(optionId, quantity) {
        if (Number(selected[optionId] || 0) <= 0) return
        var next = ({})
        for (var key in selected) next[key] = selected[key]
        next[optionId] = Math.max(1, Math.min(99, Number(quantity || 1)))
        selected = next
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
        var extraTotal = 0
        for (var e = 0; e < dlg.optionalExtras.length; e++)
            extraTotal += Number(dlg.optionalExtras[e].price || 0)
        total += extraTotal
        return Math.round(total * 100) / 100
    }

    readonly property real total: Number(productData.price || 0) + extras

    readonly property bool valid: {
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
        var result = Pos.add_to_cart_with_pasta(productId, quantities, noteField.text.trim(), dlg.optionalExtras)
        if (!result.ok) {
            errorText = result.message || "No se pudo agregar la pasta."
            return
        }
        close()
        if (chargeOnly) chargePastaRequested()
    }

    function rebuildSuggestions() {
        sugModel.clear()
        var term = searchField.text.trim().toLowerCase()
        if (term.length === 0) { sug.close(); return }
        var cat = dlg.categories[dlg.activeIndex]
        if (!cat) return
        var opts = cat.options || []
        for (var i = 0; i < opts.length; i++) {
            if (String(opts[i].name || "").toLowerCase().indexOf(term) >= 0) {
                sugModel.append({ idx: i, id: opts[i].id, label: opts[i].name,
                                 price: Number(opts[i].price || 0) })
            }
        }
        if (sugModel.count > 0) sug.open(); else sug.close()
    }

    C.Popup {
        id: extraPopup
        modal: true
        anchors.centerIn: C.Overlay.overlay
        width: Math.min(420, parent ? parent.width - 40 : 420)
        padding: 16
        background: Rectangle {
            color: T.surface
            radius: 10
            border.color: T.border
            border.width: 1
        }
        ColumnLayout {
            anchors.fill: parent
            spacing: 10
            Text {
                text: "Agregar opcional"
                font.pixelSize: Theme.fontSubtitle
                font.weight: Font.DemiBold
                color: T.text
            }
            SuggestField {
                id: extraNameField
                Layout.fillWidth: true
                rows: dlg.extraRows
                placeholderText: "Ej. Camarones"
                onPicked: function(row) {
                    extraPriceField.text = Number(row.price || 0).toFixed(2)
                }
            }
            Field {
                id: extraPriceField
                Layout.fillWidth: true
                placeholderOverride: "Costo adicional"
                validator: DoubleValidator { bottom: 0; decimals: 2 }
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                AppButton {
                    variant: "secondary"
                    text: "Cancelar"
                    onClicked: extraPopup.close()
                }
                AppButton {
                    variant: "primary"
                    text: "Agregar"
                    onClicked: {
                        var nm = extraNameField.text.trim()
                        var pr = Number(extraPriceField.text || 0)
                        if (!nm) return
                        dlg.addExtra(nm, pr)
                        extraNameField.clear()
                        extraPriceField.text = ""
                        extraPopup.close()
                    }
                }
            }
        }
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ProductThumbnail {
                Layout.preferredWidth: 56
                Layout.preferredHeight: 56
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
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

        // Pestañas de categoría
        Flickable {
            Layout.fillWidth: true
            Layout.preferredHeight: 38
            contentWidth: tabsRow.implicitWidth
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Row {
                id: tabsRow
                spacing: 6
                Repeater {
                    model: dlg.categories
                    delegate: Rectangle {
                        required property var modelData
                        required property int index
                        height: 34
                        width: tabText.implicitWidth + 24
                        radius: 17
                        color: dlg.activeIndex === index ? T.accent : tabMouse.containsMouse ? T.hover : T.surface
                        border.width: dlg.activeIndex === index ? 0 : 1
                        border.color: T.border
                        Text {
                            id: tabText
                            anchors.centerIn: parent
                            text: modelData.name
                            font.pixelSize: Theme.fontSmall + 0.5
                            font.weight: Font.Medium
                            color: dlg.activeIndex === index ? T.white : T.text
                        }
                        MouseArea {
                            id: tabMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                dlg.activeIndex = index
                                searchField.text = ""
                                sug.close()
                            }
                        }
                    }
                }
            }
        }

        // Resumen de la categoría activa
        Text {
            Layout.fillWidth: true
            visible: dlg.activeIndex >= 0 && dlg.activeIndex < dlg.categories.length
            text: dlg.activeIndex >= 0 && dlg.activeIndex < dlg.categories.length
                  ? dlg.categories[dlg.activeIndex].name + " — " + dlg.summary(dlg.categories[dlg.activeIndex])
                  : ""
            font.pixelSize: Theme.fontSmall
            color: T.textSec
            elide: Text.ElideRight
        }

        // Campo de búsqueda con sugerencias
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 40
            C.TextField {
                id: searchField
                anchors.fill: parent
                placeholderText: dlg.activeIndex >= 0 && dlg.activeIndex < dlg.categories.length
                                 ? "Buscar en " + dlg.categories[dlg.activeIndex].name + "…" : "Buscar…"
                color: T.text
                background: Rectangle {
                    radius: 8
                    color: T.fieldBg
                    border.color: T.border
                    border.width: 1
                }
                onTextChanged: dlg.rebuildSuggestions()
            }
            C.Popup {
                id: sug
                y: searchField.height + 4
                width: parent.width
                padding: 4
                closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutside
                background: Rectangle {
                    color: T.surface
                    radius: 8
                    border.color: T.border
                    border.width: 1
                }
                contentItem: ListView {
                    id: sugList
                    clip: true
                    implicitHeight: Math.min(contentHeight, 8 * 34)
                    interactive: contentHeight > 8 * 34
                    model: sugModel
                    spacing: 2
                    delegate: C.ItemDelegate {
                        id: sugDel
                        required property var model
                        required property int index
                        width: sugList.width
                        height: 32
                        contentItem: RowLayout {
                            spacing: 8
                            Text {
                                Layout.fillWidth: true
                                text: sugDel.model.label
                                font.pixelSize: 13
                                color: T.text
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                            }
                            Text {
                                text: Number(sugDel.model.price || 0) > 0
                                      ? "+" + Bridge.money(Number(sugDel.model.price)) : ""
                                font.pixelSize: 12
                                color: T.textSec
                            }
                        }
                        background: Rectangle {
                            radius: 5
                            color: sugDel.index === sugList.currentIndex
                                   ? Qt.rgba(0.145, 0.388, 0.921, 0.12) : "transparent"
                        }
                        onClicked: {
                            var cat = dlg.categories[dlg.activeIndex]
                            var opt = cat.options[sugDel.model.idx]
                            dlg.toggleOption(opt)
                        }
                    }
                }
            }
        }

        // Opciones seleccionadas de la categoría activa
        C.ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: parent.width
                spacing: 6

                Repeater {
                    model: dlg.activeIndex >= 0 && dlg.activeIndex < dlg.categories.length
                           ? (dlg.categories[dlg.activeIndex].options || []) : []
                    delegate: Rectangle {
                        id: selRow
                        required property var modelData
                        visible: Number(dlg.selected[modelData.id] || 0) > 0
                        Layout.fillWidth: true
                        Layout.preferredHeight: visible ? 44 : 0
                        radius: 7
                        color: T.selected
                        border.width: 1
                        border.color: T.accent

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 8
                            spacing: 9
                            Icon { name: "check"; size: 16; color: T.accent }
                            Text {
                                Layout.fillWidth: true
                                text: selRow.modelData.name
                                font.pixelSize: Theme.fontBody
                                font.weight: Font.DemiBold
                                color: T.text
                            }
                            Text {
                                text: Number(selRow.modelData.price || 0) > 0
                                      ? "+" + Bridge.money(Number(selRow.modelData.price)) : "Incluido"
                                font.pixelSize: Theme.fontSmall
                                color: T.textSec
                            }
                            SpinBox {
                                Layout.preferredWidth: 110
                                Layout.preferredHeight: 32
                                from: 1; to: 99
                                value: Number(dlg.selected[selRow.modelData.id] || 1)
                                editable: true
                                onValueModified: dlg.setQuantity(selRow.modelData.id, value)
                            }
                            AppButton {
                                size: "small"
                                variant: "danger"
                                iconName: "x"
                                text: ""
                                onClicked: dlg.toggleOption(selRow.modelData)
                            }
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    visible: dlg.activeIndex >= 0 && dlg.activeIndex < dlg.categories.length
                             && dlg.selectedCount(dlg.categories[dlg.activeIndex]) === 0
                    text: "Escribe para buscar y agregar opciones."
                    color: T.textSec
                    font.pixelSize: Theme.fontSmall
                }
            }
        }

        // Opcionales (ej. camarones) con costo adicional
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Text {
                text: "Opcionales"
                font.pixelSize: Theme.fontSmall
                font.weight: Font.DemiBold
                color: T.textSec
            }
            Item { Layout.fillWidth: true }
            AppButton {
                size: "small"
                variant: "secondary"
                iconName: "plus"
                text: "Agregar opcional"
                onClicked: extraPopup.open()
            }
        }

        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: dlg.optionalExtras
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    height: 28
                    width: chipText.implicitWidth + 26
                    radius: 14
                    color: T.selected
                    border.width: 1
                    border.color: T.accent
                    Row {
                        anchors.centerIn: parent
                        spacing: 6
                        Text {
                            id: chipText
                            text: modelData.name + " (" + Bridge.money(Number(modelData.price || 0)) + ")"
                            font.pixelSize: 12
                            color: T.text
                        }
                        Text {
                            text: "×"
                            font.pixelSize: 12
                            color: T.danger
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: dlg.removeExtra(index)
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
