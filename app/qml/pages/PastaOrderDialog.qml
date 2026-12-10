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
    height: Math.min(660, parent ? parent.height - 28 : 660)
    padding: 18
    title: "Arma tu pasta"

    signal chargePastaRequested()   // lo usa PosPage.qml; no quitar
    signal addedToComanda()         // emitida al agregar con éxito

    property int productId: 0
    property real basePrice: 0
    property var categories: []
    property var picked: ({})       // idCategoria -> [idOpcion]
    property var extras: []
    property string errorText: ""
    readonly property real total: extras.reduce(function(s, e) { return s + e.price }, basePrice)

    function openFor(pid) {
        var r = Pos.pasta_options(pid)
        if (!r.ok) { Bridge.notify("No disponible", r.message || "", "warning"); return }
        productId = pid
        basePrice = Number(r.product.price || 0)
        picked = ({}); extras = []; errorText = ""; note.text = ""
        categories = []
        categories = r.categories || []
        extraName.clear(); extraPrice.text = ""
        extraName.rows = (Pos.pasta_extras() || []).map(function(x, i) {
            return { id: i + 1, label: x.name + " — " + Bridge.money(x.price),
                     text: x.name, search: x.name, price: x.price }
        })
        open()
    }
    function setPicked(cid, ids) {
        var next = Object.assign({}, picked)
        next[cid] = ids
        picked = next
        errorText = ""
    }
    function optionName(cat, oid) {
        var o = cat.options.find(function(x) { return x.id === oid })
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
        var r = Pos.add_to_cart_with_pasta(productId, ids, note.text.trim(), extras)
        if (!r.ok) { errorText = r.message || "No se pudo agregar."; return }
        Bridge.notify("Agregado", "Pasta agregada a la comanda.", "success")
        addedToComanda()
        close()   // la cuenta queda abierta en el Punto de venta
    }

    contentItem: ColumnLayout {
        spacing: 12

        C.ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth

            GridLayout {
                width: scroll.availableWidth
                columns: 2
                columnSpacing: 12
                rowSpacing: 12

                Repeater {
                    model: dlg.categories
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
                                    dlg.setPicked(cid, i > 0 ? [cat.modelData.options[i - 1].id] : [])
                                    return
                                }
                                var now = dlg.picked[cid] || []
                                if (i > 0 && now.indexOf(cat.modelData.options[i - 1].id) < 0)
                                    dlg.setPicked(cid, now.concat([cat.modelData.options[i - 1].id]))
                                currentIndex = 0
                            }
                        }
                        Flow {
                            Layout.fillWidth: true
                            spacing: 5
                            visible: cat.multi
                            Repeater {
                                model: cat.multi ? (dlg.picked[cat.modelData.id] || []) : []
                                delegate: AppButton {
                                    required property var modelData
                                    size: "small"
                                    variant: "secondary"
                                    text: dlg.optionName(cat.modelData, modelData) + "  ×"
                                    onClicked: dlg.setPicked(cat.modelData.id,
                                        dlg.picked[cat.modelData.id].filter(function(x) { return x !== modelData }))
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
            AppButton { variant: "secondary"; iconName: "plus"; text: "Agregar"; onClicked: dlg.addExtra() }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 5
            Repeater {
                model: dlg.extras
                delegate: AppButton {
                    required property var modelData
                    required property int index
                    size: "small"
                    variant: "secondary"
                    text: modelData.name + " +" + Bridge.money(modelData.price) + "  ×"
                    onClicked: dlg.extras = dlg.extras.filter(function(x, i) { return i !== index })
                }
            }
        }
        Field { id: note; Layout.fillWidth: true; placeholderOverride: "Nota para cocina (opcional)" }
        Text {
            Layout.fillWidth: true
            visible: dlg.errorText !== ""
            text: dlg.errorText
            color: T.danger
            wrapMode: Text.WordWrap
        }
        RowLayout {
            Layout.fillWidth: true
            Text {
                Layout.fillWidth: true
                text: "Total: " + Bridge.money(dlg.total)
                color: T.accent
                font.pixelSize: Theme.fontSubtitle
                font.weight: Font.Bold
            }
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dlg.close() }
            AppButton { variant: "primary"; iconName: "shopping-cart"; text: "Agregar a la comanda"; onClicked: dlg.submit() }
        }
    }
}