import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Catálogo: categorías + productos (tabla profesional) con ABM completo. */
C.Page {
    id: page
    padding: 16
    background: null

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        SectionHeader {
            Layout.fillWidth: true
            title: "Catálogo"
            subtitle: Catalog.products.count + " productos · " +
                      Catalog.categories.count + " categorías"
            AppButton {
                variant: "ghost"
                iconText: "🏷"
                text: "Nueva categoría"
                onClicked: window.requireUnlock("nuevaCategoria")
            }
            AppButton {
                iconText: "＋"
                text: "Nuevo producto"
                onClicked: window.requireUnlock("nuevoProducto")
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14

            // ---------- panel de categorías ----------
            Card {
                title: "Categorías"
                Layout.preferredWidth: 250
                Layout.fillHeight: true

                ListView {
                    id: catList
                    anchors.fill: parent
                    clip: true
                    spacing: 6
                    model: Catalog.categories
                    boundsBehavior: Flickable.StopAtBounds
                    C.ScrollBar.vertical: C.ScrollBar {}

                    delegate: Rectangle {
                        width: catList.width
                        height: 40
                        radius: 6
                        color: catMouse.containsMouse ? T.rowAlt : "transparent"
                        border.width: 1
                        border.color: T.border

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 4
                            Text {
                                text: model.name
                                font.pixelSize: 13
                                color: T.text
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                            IconButton {
                                width: 24; height: 24
                                glyph: "✎"
                                tip: "Editar"
                                enabled: Security.unlocked
                                glyphColor: T.textSec
                                onClicked: categoryDialog.openFor(model.id)
                            }
                            IconButton {
                                width: 24; height: 24
                                glyph: "🗑"
                                tip: "Eliminar"
                                enabled: Security.unlocked
                                glyphColor: T.danger
                                onClicked: deleteCatDialog.openFor(model.id, model.name)
                            }
                        }
                        MouseArea {
                            id: catMouse
                            anchors.fill: parent
                            hoverEnabled: true
                        }
                    }

                    EmptyState {
                        anchors.centerIn: parent
                        visible: catList.count === 0
                        glyph: "🏷"
                        title: "Sin categorías"
                        detail: "Crea categorías para organizar el menú."
                    }
                }
            }

            // ---------- tabla de productos ----------
            Card {
                title: "Productos"
                Layout.fillWidth: true
                Layout.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Field {
                            id: searchInput
                            Layout.preferredWidth: 260
                            placeholderOverride: "Buscar producto…"
                            onTextChanged: searchTimer.restart()
                        }
                        Timer { id: searchTimer; interval: 220; onTriggered: Catalog.set_search(searchInput.text) }
                        Text {
                            text: "Doble clic para editar · requiere desbloquear edición"
                            font.pixelSize: 11
                            color: T.textSec
                            visible: !Security.unlocked
                        }
                    }

                    DataTable {
                        id: productsTable
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Catalog.products
                        columns: [
                            { title: "Producto", role: "name", w: 2.6 },
                            { title: "Categoría", role: "category_name", w: 1.8 },
                            { title: "Precio", role: "price", w: 1.2, fmt: "money", align: "right" },
                            { title: "Receta", role: "recipe_count", w: 0.9, fmt: "int", align: "right" },
                            { title: "Disponible", role: "available", w: 1.3, type: "badge", align: "center" },
                            { title: "", role: "id", w: 1.1, type: "actions", act: "edit" }
                        ]
                        onRowDoubleClicked: function (index) {
                            if (Security.unlocked)
                                productDialog.openFor(Catalog.products.rows[index].id)
                        }
                        onActionClicked: function (index, act) {
                            if (!Security.unlocked) {
                                Bridge.notify("Edición bloqueada",
                                              "Desbloquea la edición desde el menú de usuario.",
                                              "warning")
                                return
                            }
                            var row = Catalog.products.rows[index]
                            if (act === "edit") productDialog.openFor(row.id)
                        }
                    }
                }
            }
        }
    }

    ProductDialog { id: productDialog }
    CategoryDialog { id: categoryDialog }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "nuevaCategoria")
                categoryDialog.openFor(null)
            else if (action === "nuevoProducto")
                productDialog.openFor(null)
        }
    }

    ConfirmDialog {
        id: deleteCatDialog
        property int targetId: 0
        function openFor(id, name) {
            targetId = id
            message = "¿Eliminar la categoría \"" + name + "\"? Los productos " +
                      "quedarán sin categoría."
            open()
        }
        onConfirmed: {
            var r = Catalog.delete_category(targetId)
            Bridge.notify(r.ok ? "Categoría eliminada" : "Error",
                          r.message || "", r.ok ? "success" : "error")
        }
    }
}
