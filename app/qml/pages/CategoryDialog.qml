import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Alta/edición de categoría (nombre y orden). */
C.Dialog {
    id: dialog
    width: 360
    standardButtons: C.Dialog.NoButton

    property int editingId: 0

    function openFor(id) {
        editingId = id ? id : 0
        if (editingId) {
            var row = Catalog.categories.rows.find(function (c) { return c.id === editingId })
            nameInput.text = row ? row.name : ""
            sortInput.text = row ? String(row.sort) : "0"
        } else {
            nameInput.text = ""
            sortInput.text = "0"
        }
        open()
        nameInput.forceActiveFocus()
    }

    ColumnLayout {
        width: parent.width
        spacing: 10

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Nombre"; font.pixelSize: 12; color: T.textSec }
            Field { id: nameInput; Layout.fillWidth: true; placeholderOverride: "Ej. Bebidas" }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Orden de despliegue"; font.pixelSize: 12; color: T.textSec }
            Field {
                id: sortInput
                Layout.fillWidth: true
                validator: IntValidator { bottom: 0; top: 9999 }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "ghost"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: dialog.editingId ? "Guardar cambios" : "Crear categoría"
                onClicked: {
                    var r = dialog.editingId
                        ? Catalog.rename_category(dialog.editingId, nameInput.text,
                                                  Number(sortInput.text || 0))
                        : Catalog.add_category(nameInput.text, Number(sortInput.text || 0))
                    Bridge.notify(r.ok ? "Listo" : "Error", r.message || "",
                                  r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
        }
    }
}
