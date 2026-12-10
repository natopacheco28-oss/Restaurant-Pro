import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property int productId: 1
    property real basePrice: 0
    property var categories: []
    property var picked: ({})
    property var extras: []
    property string errorText: ""
    readonly property real total: extras.reduce(function(s, e) { return s + e.price }, basePrice)

    function load() {
        var r = Pos.pasta_options(productId)
        if (!r || !r.ok) { Bridge.notify("No disponible", (r && r.message) || "No se pudo cargar.", "warning"); return }
        basePrice = Number(r.product.price || 0)
        categories = r.categories || []
        picked = ({}); extras = []; errorText = ""
        if (noteField) noteField.text = ""
    }
    function setPicked(cid, ids) {
        var next = Object.assign({}, picked)
        next[cid] = ids
        picked = next
        errorText = ""
    }
    function optionName(cat, oid) {
        var o = (cat.options || []).find(function(x) { return x.id === oid })
        return o ? o.name : ""
    }
    function addExtra() {
        var name = extraName.text.trim()
        var price = Number(extraPrice.text.replace(",", "."))
        if (!name || !(price >= 0)) { errorText = "Escribe el opcional y un costo válido."; return }
        extras = extras.concat([{ name: name, price: price }])
        extraName.clear(); extraPrice.text = ""; errorText = ""
    }
    function submit() {
        var ids = []
        for (var k in picked) ids = ids.concat(picked[k])
        if (!ids.length) { errorText = "Selecciona al menos un ingrediente."; return }
        var r = Pos.add_to_cart_with_pasta(productId, ids, noteField.text.trim(), extras)
        if (!r || !r.ok) { errorText = (r && r.message) || "No se pudo agregar."; return }
        errorText = ""
        Bridge.notify("Agregado", "Pasta agregada al carrito.", "success")
    }

    Component.onCompleted: load()

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        SectionHeader {
            Layout.fillWidth: true
            title: "Arma tu pasta"
            subtitle: "Selecciona ingredientes y agrégalos al carrito."
            AppButton { variant: "secondary"; iconName: "refresh-cw"; text: "Actualizar"; onClicked: page.load() }
        }

        C.ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth

            GridLayout {
                width: parent.availableWidth
                columns: 2
                columnSpacing: 12
                rowSpacing: 12

                Repeater {
                    model: page.categories
                    delegate: ColumnLayout {
                        id: cat
                        required property var modelData
                        readonly property bool multi: modelData.selection_mode !== "single"
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        Layout.alignment: Qt.AlignTop
                        spacing: 5

                        Text {
                            text: cat.modelData.name + (cat.modelData.required ? " *" : "")
                            color: T.textSec
                            font.pixelSize: Theme.fontSmall
                        }
                        Combo {
                            Layout.fillWidth: true
                            model: [cat.multi ? "Agregar…" : "Elegir…"].concat(
                                       cat.modelData.options.map(function(o) { return o.name }))
                            currentIndex: 0
                            onActivated: function(i) {
                                var cid = cat.modelData.id
                                if (!cat.multi) {
                                    page.setPicked(cid, i > 0 ? [cat.modelData.options[i - 1].id] : [])
                                    return
                                }
                                var now = page.picked[cid] || []
                                if (i > 0 && now.indexOf(cat.modelData.options[i - 1].id) < 0)
                                    page.setPicked(cid, now.concat([cat.modelData.options[i - 1].id]))
                                currentIndex = 0
                            }
                        }
                        Flow {
                            Layout.fillWidth: true
                            spacing: 5
                            visible: cat.multi
                            Repeater {
                                model: cat.multi ? (page.picked[cat.modelData.id] || []) : []
                                delegate: AppButton {
                                    required property var modelData
                                    size: "small"
                                    variant: "secondary"
                                    text: page.optionName(cat.modelData, modelData) + "  ×"
                                    onClicked: page.setPicked(cat.modelData.id,
                                        page.picked[cat.modelData.id].filter(function(x) { return x !== modelData }))
                                }
                            }
                        }
                    }
                }
            }
        }

        Text { text: "Opcional con costo adicional"; color: T.text; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            SuggestField {
                id: extraName
                Layout.fillWidth: true
                placeholderText: "Ej. Camarones"
                onPicked: function(row) { extraPrice.text = Number(row.price).toFixed(2) }
            }
            Field {
                id: extraPrice
                Layout.preferredWidth: 120
                placeholderOverride: "Costo"
            }
            AppButton { variant: "secondary"; iconName: "plus"; text: "Agregar"; onClicked: page.addExtra() }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 5
            Repeater {
                model: page.extras
                delegate: AppButton {
                    required property var modelData
                    required property int index
                    size: "small"
                    variant: "secondary"
                    text: modelData.name + " +" + Bridge.money(modelData.price) + "  ×"
                    onClicked: page.extras = page.extras.filter(function(x, i) { return i !== index })
                }
            }
        }
        Field { id: noteField; Layout.fillWidth: true; placeholderOverride: "Nota para cocina (opcional)" }
        Text {
            Layout.fillWidth: true
            visible: page.errorText !== ""
            text: page.errorText
            color: T.danger
            wrapMode: Text.WordWrap
        }
        RowLayout {
            Layout.fillWidth: true
            Text {
                Layout.fillWidth: true
                text: "Total: " + Bridge.money(page.total)
                color: T.accent
                font.pixelSize: Theme.fontSubtitle
                font.weight: Font.Bold
            }
            AppButton { variant: "primary"; iconName: "shopping-cart"; text: "Agregar al carrito"; onClicked: page.submit() }
        }
    }
}