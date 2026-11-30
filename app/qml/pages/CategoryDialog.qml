import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Alta/edición de categoría (solo nombre). */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    property int editingId: 0

    property real keepSort: 0

    function openFor(id) {
        editingId = id ? id : 0
        if (editingId) {
            var row = Catalog.categories.rows.find(function (c) { return c.id === editingId })
            nameInput.text = row ? row.name : ""
            keepSort = row ? Number(row.sort) : 0
        } else {
            nameInput.text = ""
            keepSort = 0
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
        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "secondary"; text: "Cancelar"; onClicked: dialog.reject() }
            AppButton {
                text: dialog.editingId ? "Guardar cambios" : "Crear categoría"
                onClicked: {
                    var r = dialog.editingId
                        ? Catalog.rename_category(dialog.editingId, nameInput.text,
                                                  dialog.keepSort)
                        : Catalog.add_category(nameInput.text, 0)
                    Bridge.notify(r.ok ? "Listo" : "Error", r.message || "",
                                  r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
        }
    }
}
