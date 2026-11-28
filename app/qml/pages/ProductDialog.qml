import QtQuick
import QtQuick.Controls as C
import QtQuick.Dialogs
import QtQuick.Layouts
import "../components"

/* Alta/edición de producto con receta (insumos + cantidades) e imagen. */
C.Dialog {
    id: dialog
    width: 560
    height: 600
    standardButtons: C.Dialog.NoButton

    property int editingId: 0
    property var recipe: []          // [{ingredient_id, ingredient_name, unit, quantity}]

    onRecipeChanged: syncRecipeModel()

    function syncRecipeModel() {
        recipeModel.clear()
        for (var i = 0; i < recipe.length; i++)
            recipeModel.append({
                name: recipe[i].ingredient_name
                      || ("Insumo " + recipe[i].ingredient_id),
                qty: recipe[i].quantity || 0
            })
    }

    ListModel { id: recipeModel }

    function openFor(id) {
        editingId = id ? id : 0
        categoryCombo.model = [{ label: "— Sin categoría —", value: 0 }]
            .concat(Catalog.category_options())
        if (editingId) {
            var detail = Catalog.product_detail(editingId)
            var p = detail.product || {}
            nameInput.text = p.name || ""
            priceInput.text = String(p.price || "")
            categoryCombo.currentIndex = 0
            for (var i = 0; i < categoryCombo.model.length; i++) {
                if (categoryCombo.model[i].value === (p.category_id || 0))
                    categoryCombo.currentIndex = i
            }
            availCheck.checked = p.available !== undefined ? !!p.available : true
            imagePath = p.image || ""
            recipe = detail.recipe || []
        } else {
            nameInput.text = ""
            priceInput.text = ""
            categoryCombo.currentIndex = 0
            availCheck.checked = true
            imagePath = ""
            recipe = []
        }
        open()
        nameInput.forceActiveFocus()
    }

    property string imagePath: ""

    ColumnLayout {
        width: parent.width
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            // miniatura del producto
            Rectangle {
                width: 84; height: 84
                radius: 8
                color: T.rowAlt
                border.width: 1
                border.color: T.border
                Image {
                    anchors.fill: parent
                    anchors.margins: 4
                    source: dialog.imagePath.length > 0
                            ? Bridge.file_url(dialog.imagePath) : ""
                    fillMode: Image.PreserveAspectFit
                }
                Text {
                    visible: dialog.imagePath.length === 0
                    anchors.centerIn: parent
                    text: "🍴"; font.pixelSize: 26; color: T.textSec
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: imageFileDialog.open()
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6
                Text { text: "Nombre"; font.pixelSize: 12; color: T.textSec }
                Field { id: nameInput; Layout.fillWidth: true; placeholderOverride: "Ej. Tacos al pastor" }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Text { text: "Precio"; font.pixelSize: 12; color: T.textSec }
                        Field {
                            id: priceInput
                            Layout.fillWidth: true
                            placeholderOverride: "0.00"
                            validator: DoubleValidator { bottom: 0; decimals: 2 }
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Text { text: "Categoría"; font.pixelSize: 12; color: T.textSec }
                        Combo { id: categoryCombo; Layout.fillWidth: true; textRole: "label" }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: "Imagen (opcional)"
                font.pixelSize: 12
                color: T.textSec
                elide: Text.ElideMiddle
                Layout.fillWidth: true
            }
            AppButton {
                variant: "ghost"
                text: "Elegir…"
                onClicked: imageFileDialog.open()
            }
            AppButton {
                variant: "ghost"
                visible: dialog.imagePath.length > 0
                text: "Quitar"
                onClicked: dialog.imagePath = ""
            }
        }

        C.CheckBox {
            id: availCheck
            text: "Disponible para venta"
            font.pixelSize: 12
            checked: true
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

        Text { text: "Receta (insumos que descuenta del almacén)"
               font.pixelSize: 13; font.weight: Font.DemiBold; color: T.text }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Combo {
                id: ingredientCombo
                Layout.fillWidth: true
                model: Inventory.ingredient_options()
                textRole: "label"
            }
            Field {
                id: qtyInput
                Layout.preferredWidth: 80
                placeholderOverride: "Cantidad"
                validator: DoubleValidator { bottom: 0.001; decimals: 3 }
            }
            AppButton {
                iconText: "＋"
                text: "Agregar"
                onClicked: {
                    var opt = ingredientCombo.model[ingredientCombo.currentIndex]
                    var q = Number(qtyInput.text || 0)
                    if (!opt || q <= 0) {
                        Bridge.notify("Receta", "Elige un insumo y una cantidad.",
                                      "warning")
                        return
                    }
                    dialog.recipe = dialog.recipe.concat([{
                        ingredient_id: opt.value,
                        ingredient_name: opt.label,
                        unit: "",
                        quantity: q
                    }])
                    qtyInput.text = ""
                }
            }
        }

        ListView {
            id: recipeList
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(150, recipeModel.count * 34 + 6)
            clip: true
            spacing: 3
            model: recipeModel
            delegate: Rectangle {
                width: recipeList.width
                height: 30
                radius: 5
                color: T.rowAlt
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 4
                    Text {
                        text: model.name
                        font.pixelSize: 12
                        color: T.text
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    Text {
                        text: Number(model.qty).toLocaleString(Qt.locale(), "f", 3)
                        font.pixelSize: 12
                        color: T.textSec
                    }
                    IconButton {
                        width: 22; height: 22
                        glyph: "✕"
                        glyphColor: T.danger
                        onClicked: {
                            var arr = []
                            for (var i = 0; i < dialog.recipe.length; i++) {
                                if (i !== index) arr.push(dialog.recipe[i])
                            }
                            dialog.recipe = arr
                        }
                    }
                }
            }
            EmptyState {
                anchors.centerIn: parent
                visible: recipeModel.count === 0
                glyph: "🥘"
                title: "Sin receta"
                detail: "Sin receta el producto NO descuenta inventario."
            }
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "ghost"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: dialog.editingId ? "Guardar cambios" : "Crear producto"
                onClicked: {
                    var r = Catalog.save_product({
                        id: dialog.editingId || 0,
                        name: nameInput.text,
                        price: Number(priceInput.text || 0),
                        category_id: categoryCombo.model[categoryCombo.currentIndex]
                                     ? categoryCombo.model[categoryCombo.currentIndex].value : 0,
                        image: dialog.imagePath,
                        available: availCheck.checked,
                        recipe: dialog.recipe
                    })
                    Bridge.notify(r.ok ? "Listo" : "Error", r.message || "",
                                  r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
        }
    }

    FileDialog {
        id: imageFileDialog
        title: "Elegir imagen del producto"
        nameFilters: ["Imágenes (*.png *.jpg *.jpeg *.bmp *.webp)"]
        onAccepted: dialog.imagePath = selectedFile.toString()
            .replace("file:///", "").replace("file://", "")
    }
}
