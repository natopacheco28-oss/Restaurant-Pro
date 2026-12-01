import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* Permiso para configurar el Firewall de Windows (APK de meseros).
   Se muestra al iniciar si faltan reglas, o desde Configuración → Cocina /
   Red. Nada cambia hasta que el usuario pulsa «Permitir» Y acepta el aviso
   de administrador de Windows (UAC). */
DialogWindow {
    id: dialog
    objectName: "firewallDialog"
    title: "Permitir la conexión de la APK"
    preferredWidth: 560
    standardButtons: C.Dialog.NoButton

    property var st: ({})
    property bool waiting: false

    function openWith(status) {
        st = status || ({})
        waiting = false
        privateCheck.checked = false
        open()
    }

    ColumnLayout {
        width: parent.width
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            Rectangle {
                Layout.preferredWidth: 44
                Layout.preferredHeight: 44
                Layout.alignment: Qt.AlignTop
                radius: 22
                color: T.warningBg
                Icon { anchors.centerIn: parent; name: "shield-alert"; size: 22; color: T.warning }
            }
            Text {
                Layout.fillWidth: true
                text: "El Firewall de Windows puede impedir que Restaurant Pro Móvil " +
                      "encuentre esta PC y le envíe comandas. ¿Quieres que Restaurant Pro " +
                      "agregue las reglas necesarias?"
                font.pixelSize: Theme.fontBody
                color: T.text
                wrapMode: Text.WordWrap
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: rulesCol.implicitHeight + 24
            radius: Theme.buttonRadius
            color: T.subtle
            border.width: 1
            border.color: T.border
            ColumnLayout {
                id: rulesCol
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
                spacing: 6
                Text { text: "Se permitirá, solo desde la red local (Ethernet o WiFi, aunque " +
                             "Windows la marque como «Pública»):"
                       font.pixelSize: 12; color: T.textSec; wrapMode: Text.WordWrap
                       Layout.fillWidth: true }
                RuleLine { ok: !!dialog.st.program
                           text: "Restaurant Pro (este programa)" }
                RuleLine { ok: !!dialog.st.tcp
                           text: ((dialog.st.port || 5510) >= 5510 && (dialog.st.port || 5510) <= 5515
                                  ? "TCP 5510–5515" : "TCP " + dialog.st.port) +
                                 " — comandas de los teléfonos" }
                RuleLine { ok: !!dialog.st.mdns
                           text: "UDP 5353 — detección automática (mDNS)" }
                RuleLine { ok: !!dialog.st.broadcast
                           text: "UDP 5510 — detección por broadcast" }
                RuleLine {
                    visible: (dialog.st.blocks || 0) > 0
                    ok: false
                    text: "Desactivar " + (dialog.st.blocks || 0) +
                          " regla(s) de Windows que bloquean este programa"
                }
            }
        }

        CheckBox {
            id: privateCheck
            visible: !!dialog.st.public
            font.pixelSize: 12
            Layout.fillWidth: true
            text: "Además, marcar la red como «Privada» (opcional)"
        }

        Text {
            Layout.fillWidth: true
            text: "Windows te pedirá permiso de administrador. Solo pueden conectarse " +
                  "equipos de tu red local (nunca desde internet). Puedes cambiarlo " +
                  "después en Configuración → Cocina / Red."
            font.pixelSize: 11
            color: T.textSec
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            AppButton {
                variant: "ghost"
                text: "No volver a preguntar"
                enabled: !dialog.waiting
                onClicked: {
                    Comandas.set_firewall_prompt(false)
                    dialog.close()
                    Bridge.notify("Firewall", "No se volverá a preguntar. Puedes " +
                                  "configurarlo en Configuración → Cocina / Red.", "info")
                }
            }
            Item { Layout.fillWidth: true }
            AppButton {
                variant: "secondary"
                text: "Ahora no"
                enabled: !dialog.waiting
                onClicked: dialog.close()
            }
            AppButton {
                objectName: "firewallAllow"
                iconName: "shield-check"
                text: dialog.waiting ? "Esperando a Windows…" : "Permitir"
                enabled: !dialog.waiting
                onClicked: {
                    var r = Comandas.apply_firewall(privateCheck.visible && privateCheck.checked)
                    if (r.ok) dialog.waiting = true
                    else Bridge.notify("Firewall", r.message || "", "error")
                }
            }
        }
    }

    Connections {
        target: Comandas
        function onFirewallApplied(r) {
            if (!dialog.waiting) return
            dialog.waiting = false
            if (r.ok) dialog.close()
            Bridge.notify("Firewall", r.message || "",
                          r.ok ? "success" : (r.cancelled ? "warning" : "error"))
        }
    }

    component RuleLine: RowLayout {
        property bool ok: false
        property string text: ""
        Layout.fillWidth: true
        spacing: 8
        Icon { name: parent.ok ? "circle-check" : "circle-plus"; size: 14
               color: parent.ok ? T.success : T.accent }
        Text {
            Layout.fillWidth: true
            text: parent.text + (parent.ok ? " (ya permitido)" : "")
            font.pixelSize: 12
            color: T.text
            wrapMode: Text.WordWrap
        }
    }
}
