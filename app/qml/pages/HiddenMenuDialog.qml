import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"

/* Menú oculto de mantenimiento (Ctrl+P): reset de datos operativos. */
C.Dialog {
    id: dialog
    width: 440
    standardButtons: C.Dialog.NoButton

    ColumnLayout {
        width: parent.width
        spacing: 10

        Text {
            text: "Herramientas de mantenimiento"
            font.pixelSize: 15
            font.weight: Font.DemiBold
            color: T.text
        }
        Text {
            Layout.fillWidth: true
            text: "Elimina ventas, caja, movimientos, lotes y listas de " +
                  "compras conservando catálogo, insumos y ajustes. " +
                  "Se crea un respaldo automático antes de borrar. " +
                  "Escribe BORRAR para confirmar."
            font.pixelSize: 12
            color: T.textSec
            wrapMode: Text.WordWrap
        }

        Field {
            id: confirmInput
            Layout.fillWidth: true
            placeholderOverride: "BORRAR"
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "ghost"; text: "Cerrar"; onClicked: dialog.close() }
            AppButton {
                variant: "danger"
                text: "Reiniciar datos operativos"
                onClicked: {
                    var r = Security.reset_data(confirmInput.text)
                    Bridge.notify("Mantenimiento", r.message || "",
                                  r.ok ? "success" : "error")
                    if (r.ok) {
                        confirmInput.text = ""
                        dialog.close()
                    }
                }
            }
        }
    }
}
