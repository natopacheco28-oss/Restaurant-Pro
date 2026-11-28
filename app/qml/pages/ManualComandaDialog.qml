import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Comanda manual hacia la cocina desde el PC (probar sin APK).
   Usada por la página Cocina. */
C.Dialog {
    id: dialog
    width: 420
    standardButtons: C.Dialog.NoButton

    ListModel { id: itemModel }

    function _addRow() {
        itemModel.append({ name: "", qty: 1, note: "" })
    }

    onAboutToShow: {
        waiterInput.text = ""
        tableInput.text = ""
        noteInput.text = ""
        itemModel.clear()
        _addRow()
        _addRow()
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                spacing: 4
                Text { text: "Mesero"; font.pixelSize: 12; color: T.textSec }
                Field { id: waiterInput; Layout.fillWidth: true }
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                spacing: 4
                Text { text: "Mesa"; font.pixelSize: 12; color: T.textSec }
                Field { id: tableInput; Layout.fillWidth: true }
            }
        }

        Repeater {
            model: itemModel
            delegate: RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Field {
                    Layout.fillWidth: true
                    text: model.name
                    placeholderOverride: "Producto"
                    onTextChanged: itemModel.set(index, { "name": text })
                }
                Field {
                    Layout.preferredWidth: 46
                    text: model.qty
                    validator: IntValidator { bottom: 1; top: 99 }
                    onTextChanged: itemModel.set(index, { "qty": parseInt(text || "1") })
                }
                IconButton {
                    width: 24; height: 24; glyph: "✕"; glyphColor: T.danger
                    onClicked: if (itemModel.count > 1) itemModel.remove(index)
                }
            }
        }

        AppButton {
            variant: "ghost"
            iconText: "＋"
            text: "Agregar producto"
            onClicked: dialog._addRow()
        }

        Field {
            id: noteInput
            Layout.fillWidth: true
            placeholderOverride: "Nota para la cocina (opcional)"
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "ghost"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: "Enviar a cocina"
                onClicked: {
                    var items = []
                    for (var i = 0; i < itemModel.count; i++) {
                        var it = itemModel.get(i)
                        if (String(it.name).trim().length > 0)
                            items.push({ name: it.name, qty: it.qty, note: it.note })
                    }
                    var r = Comandas.create_comanda({
                        waiter: waiterInput.text,
                        table: tableInput.text,
                        note: noteInput.text,
                        items: items
                    })
                    Bridge.notify("Comanda", r.message || "",
                                  r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
        }
    }
}
