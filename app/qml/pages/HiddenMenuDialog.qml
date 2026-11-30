import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Menú oculto de mantenimiento (Ctrl+P): requiere la clave maestra.
   Permite cambiar la clave maestra y restablecer TODO el software (dejarlo
   desde cero: sin menú, clientes, datos del local ni personal de la APK). */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    ColumnLayout {
        width: parent.width
        spacing: 12

        Text {
            text: "Herramientas de mantenimiento"
            font.pixelSize: 15
            font.weight: Font.DemiBold
            color: T.text
        }
        Text {
            Layout.fillWidth: true
            text: "Acceso con la clave maestra. Puedes cambiar la clave o " +
                  "restablecer el software por completo."
            font.pixelSize: 12
            color: T.textSec
            wrapMode: Text.WordWrap
        }

        // ---------- cambiar clave maestra ----------
        AppButton {
            Layout.fillWidth: true
            variant: "secondary"
            iconName: "key-round"
            text: "Cambiar clave maestra…"
            onClicked: {
                changePwDialog.open()
            }
        }

        Rectangle {
            Layout.fillWidth: true
            height: 1
            color: T.border
        }

        // ---------- restablecer TODO ----------
        Text {
            Layout.fillWidth: true
            text: "Restablecer TODO el software"
            font.pixelSize: 13
            font.weight: Font.DemiBold
            color: T.danger
        }
        Text {
            Layout.fillWidth: true
            text: "Borra menú/catálogo, clientes y puntos, personal de la APK, " +
                  "comandas, ventas, caja, inventario, compras y los datos del " +
                  "negocio. Borra la clave maestra (al reiniciar pedirá crear una " +
                  "nueva) y conserva tu inicio de sesión (licencia) para seguir " +
                  "entrando con tu usuario. Se crea un respaldo automático antes de borrar."
            font.pixelSize: 12
            color: T.textSec
            wrapMode: Text.WordWrap
        }
        AppButton {
            Layout.fillWidth: true
            variant: "danger"
            iconName: "recycle"
            text: "Restablecer TODO (dejar desde cero)"
            onClicked: resetAllDialog.open()
        }

        Rectangle {
            Layout.fillWidth: true
            height: 1
            color: T.border
        }

        // ---------- reinicio parcial de datos operativos ----------
        Text {
            Layout.fillWidth: true
            text: "Reinicio parcial de datos operativos"
            font.pixelSize: 13
            font.weight: Font.DemiBold
            color: T.text
        }
        Text {
            Layout.fillWidth: true
            text: "Elimina ventas, caja, movimientos, lotes y listas de " +
                  "compras conservando catálogo, insumos y ajustes. " +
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
            AppButton { variant: "secondary"; text: "Cerrar"; onClicked: dialog.close() }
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

    // ---------- confirmación del restablecimiento TOTAL ----------
    DialogWindow {
        id: resetAllDialog
        preferredWidth: 480
        standardButtons: C.Dialog.NoButton

        property string targetPath: ""

        ColumnLayout {
            width: parent.width
            spacing: 12

            Text {
                text: "¿Restablecer TODO el software?"
                font.pixelSize: 15
                font.weight: Font.DemiBold
                color: T.danger
            }
            Text {
                Layout.fillWidth: true
                text: "Esta acción deja el programa como recién instalado: se " +
                      "borran el menú, los clientes, los empleados vinculados de " +
                      "la APK, las comandas, las ventas, el inventario y los datos " +
                      "del negocio. Se BORRA la clave maestra (al reiniciar pedirá " +
                      "crear una nueva) y se conserva tu inicio de sesión (licencia) " +
                      "para seguir entrando con tu usuario. Escribe REINICIAR para continuar."
                font.pixelSize: 12
                color: T.textSec
                wrapMode: Text.WordWrap
            }
            Field {
                id: resetAllInput
                Layout.fillWidth: true
                placeholderOverride: "REINICIAR"
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                AppButton {
                    variant: "secondary"
                    text: "Cancelar"
                    onClicked: {
                        resetAllInput.text = ""
                        resetAllDialog.close()
                    }
                }
                AppButton {
                    variant: "danger"
                    text: "Sí, restablecer TODO"
                    enabled: resetAllInput.text.trim() === "REINICIAR"
                    onClicked: {
                        var r = Security.factory_reset(resetAllInput.text)
                        Bridge.notify("Restablecer TODO", r.message || "",
                                      r.ok ? "success" : "error")
                        if (r.ok) {
                            resetAllInput.text = ""
                            dialog.close()
                            resetAllDialog.close()
                        }
                    }
                }
            }
        }
    }
}
