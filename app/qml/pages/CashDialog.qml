import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Caja: apertura con fondo inicial o corte con conteo. */
DialogWindow {
    id: dialog
    preferredWidth: 480
    standardButtons: C.Dialog.NoButton

    ColumnLayout {
        width: parent.width
        spacing: 10

        Text {
            text: Pos.hasCashSession ? "Corte de caja" : "Abrir caja"
            font.pixelSize: 16
            font.weight: Font.DemiBold
            color: T.text
        }
        Text {
            text: Pos.sessionInfo
            font.pixelSize: 12
            color: T.textSec
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        ColumnLayout {
            visible: !Pos.hasCashSession
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Fondo inicial"; font.pixelSize: 12; color: T.textSec }
            Field {
                id: fundInput
                Layout.fillWidth: true
                placeholderOverride: "0.00"
                validator: DoubleValidator { bottom: 0; decimals: 2 }
            }
        }

        ColumnLayout {
            visible: Pos.hasCashSession
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Efectivo contado"; font.pixelSize: 12; color: T.textSec }
            Field {
                id: countedInput
                Layout.fillWidth: true
                placeholderOverride: "0.00"
                validator: DoubleValidator { bottom: 0; decimals: 2 }
            }
            Field { id: cutNoteInput; Layout.fillWidth: true; placeholderOverride: "Nota del corte (opcional)" }
        }

        RowLayout {
            Layout.fillWidth: true
            AppButton { variant: "secondary"; text: "Cerrar"; onClicked: dialog.close() }
            AppButton {
                visible: !Pos.hasCashSession
                text: "Abrir caja"
                onClicked: {
                    var r = Pos.open_cash(Number(fundInput.text || 0), "Gerente")
                    Bridge.notify(r.ok ? "Caja abierta" : "Error",
                                  r.message || "", r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
            AppButton {
                visible: Pos.hasCashSession
                text: "Hacer corte"
                onClicked: {
                    var r = Pos.cut_cash(Number(countedInput.text || 0), cutNoteInput.text)
                    Bridge.notify(r.ok ? "Corte realizado" : "Error",
                                  r.message || (r.ok && r.change !== undefined
                                      ? "Diferencia: " + Bridge.money(r.change) : ""),
                                  r.ok ? "success" : "error")
                    if (r.ok) dialog.close()
                }
            }
        }
    }
}
