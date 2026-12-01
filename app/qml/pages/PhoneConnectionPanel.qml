import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* «Conexión con el teléfono»: la IP de ESTA PC y el puerto, en grande,
   para escribirlos a mano en la APK (no hay detección automática). Debajo,
   otras direcciones por si la principal no conecta, y un semáforo de lo que
   puede bloquear al teléfono. Se actualiza solo cada 5 s. */
Rectangle {
    id: panel
    objectName: "phonePanel"
    Layout.fillWidth: true
    Layout.preferredHeight: col.implicitHeight + 28
    radius: Theme.buttonRadius
    color: T.surface
    border.width: 1
    border.color: T.border

    property var cfg: Comandas.networkCfg
    property var fwSt: Comandas.firewall
    readonly property var others: (cfg.addresses || []).slice(1)
    readonly property string prefix: {
        var p = String(cfg.ip || "").split(".")
        return p.length === 4 ? p[0] + "." + p[1] + "." + p[2] + ".x" : ""
    }

    Component.onCompleted: if (fwSt.supported && !fwSt.checked && !fwSt.busy)
                               Comandas.check_firewall()

    function refresh() {
        var r = Comandas.network_config()
        if (r && r.ok) cfg = r
    }

    Timer {
        interval: 5000
        repeat: true
        running: panel.visible
        onTriggered: panel.refresh()
    }
    Connections {
        target: Comandas
        function onNetworkCfgChanged() { panel.cfg = Comandas.networkCfg }
    }

    ConfirmDialog {
        id: privateConfirm
        destructive: false
        heading: "¿Marcar esta red como «Privada»?"
        message: "Windows trata las redes «Públicas» como redes de cafetería y puede " +
                 "bloquear a los teléfonos. Márcala como «Privada» solo si es la red " +
                 "de tu restaurante. Windows te pedirá permiso de administrador. " +
                 "El firewall sigue activo."
        confirmText: "Marcar como Privada"
        onConfirmed: {
            var r = Comandas.make_network_private()
            Bridge.notify("Red", r.message || "", r.ok ? "info" : "error")
        }
    }

    ColumnLayout {
        id: col
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Icon { name: "smartphone"; size: 18; color: T.accent }
            Text {
                Layout.fillWidth: true
                text: "Conexión con el teléfono"
                font.pixelSize: 14; font.weight: Font.DemiBold; color: T.text
            }
            AppButton {
                variant: "ghost"; size: "small"
                iconName: "refresh-cw"; text: "Actualizar"
                onClicked: {
                    panel.refresh()
                    if (panel.fwSt.supported && !panel.fwSt.busy) Comandas.check_firewall()
                }
            }
        }

        // ---- lo que se escribe en la APK, grande ----
        Text {
            visible: !!panel.cfg.has_network
            Layout.fillWidth: true
            text: "Escribe estos datos en la APK (conexión manual):"
            font.pixelSize: 12; color: T.textSec
        }
        RowLayout {
            visible: !!panel.cfg.has_network
            Layout.fillWidth: true
            spacing: 28
            ColumnLayout {
                spacing: 0
                Text { text: "IP"; font.pixelSize: 11; color: T.textSec }
                TextEdit {
                    objectName: "phoneMainIp"
                    text: panel.cfg.ip || ""
                    readOnly: true
                    selectByMouse: true
                    font.pixelSize: 32
                    font.weight: Font.DemiBold
                    color: T.text
                }
            }
            ColumnLayout {
                spacing: 0
                Text { text: "Puerto"; font.pixelSize: 11; color: T.textSec }
                TextEdit {
                    objectName: "phoneMainPort"
                    text: String(panel.cfg.port || 5510)
                    readOnly: true
                    selectByMouse: true
                    font.pixelSize: 32
                    font.weight: Font.DemiBold
                    color: T.text
                }
            }
            Item { Layout.fillWidth: true }
        }
        Text {
            visible: !!panel.cfg.has_network
            Layout.fillWidth: true
            text: "(" + (panel.cfg.kindLabel || "Red") + ")" +
                  (panel.cfg.adapter ? "  " + panel.cfg.adapter : "")
            font.pixelSize: 12; color: T.textSec; elide: Text.ElideRight
        }
        Banner {
            objectName: "ipWarning"
            visible: !!panel.cfg.has_network && (panel.cfg.ip_warning || "").length > 0
            kind: "warning"
            text: panel.cfg.ip_warning || ""
        }
        Banner {
            objectName: "noNetwork"
            visible: !panel.cfg.has_network
            kind: "warning"
            text: panel.cfg.network_error ||
                  "No se encontró ninguna dirección de red en esta PC. Conecta el cable o el WiFi " +
                  "y pulsa Actualizar."
        }
        Banner {
            objectName: "portNotice"
            visible: (panel.cfg.port_notice || "").length > 0
            kind: "warning"
            text: panel.cfg.port_notice || ""
        }
        Banner {
            visible: (panel.cfg.start_error || "").length > 0
            kind: panel.cfg.other_instance ? "info" : "danger"
            text: panel.cfg.start_error || ""
        }

        // ---- otras direcciones (por si la principal no conecta) ----
        ColumnLayout {
            visible: panel.others.length > 0
            Layout.fillWidth: true
            spacing: 4
            Text {
                Layout.fillWidth: true
                text: "Si el teléfono no conecta, prueba con otra dirección de esta PC:"
                font.pixelSize: 12; color: T.textSec
            }
            Repeater {
                model: panel.others
                delegate: RowLayout {
                    objectName: "otherIpRow"
                    Layout.fillWidth: true
                    Layout.leftMargin: 12
                    spacing: 8
                    Icon { name: modelData.kind === "wifi" ? "wifi"
                               : modelData.kind === "ethernet" ? "ethernet-port" : "network"
                           size: 14; color: T.accent }
                    TextEdit {
                        text: modelData.ip
                        readOnly: true
                        selectByMouse: true
                        font.pixelSize: 14; font.weight: Font.DemiBold; color: T.text
                    }
                    Text {
                        Layout.fillWidth: true
                        text: modelData.kindLabel + (modelData.adapter ? " — " + modelData.adapter : "")
                        font.pixelSize: 11; color: T.textSec; elide: Text.ElideRight
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: T.border }

        // ---- semáforo ----
        StatusLine {
            objectName: "lightServer"
            label: "Servidor escuchando"
            light: panel.cfg.running ? "ok" : "bad"
            value: panel.cfg.running ? "Sí, puerto " + panel.cfg.port : "No"
        }
        StatusLine {
            objectName: "lightNetwork"
            visible: !!panel.fwSt.supported
            label: "Red"
            light: !panel.fwSt.categoryLabel ? "off"
                 : panel.fwSt.public ? "warn" : "ok"
            value: !panel.fwSt.categoryLabel ? (panel.fwSt.busy ? "revisando…" : "sin revisar")
                 : panel.fwSt.public ? "Pública (puede bloquear al teléfono)"
                 : panel.fwSt.categoryLabel
            actionText: panel.fwSt.public ? "Marcar como Privada…" : ""
            actionEnabled: !panel.fwSt.busy
            onAction: privateConfirm.open()
        }
        StatusLine {
            objectName: "lightFirewall"
            visible: !!panel.fwSt.supported
            label: "Firewall"
            light: panel.fwSt.busy || !panel.fwSt.checked ? "off" : panel.fwSt.ok ? "ok" : "bad"
            value: panel.fwSt.busy ? "revisando…" : !panel.fwSt.checked ? "sin revisar"
                 : panel.fwSt.ok ? "Permitido" : "Falta permiso"
            actionText: panel.fwSt.checked && !panel.fwSt.ok ? "Configurar firewall…" : ""
            actionName: "firewallConfigure"
            actionEnabled: !panel.fwSt.busy
            onAction: window.openFirewall(Comandas.firewall)
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: T.border }

        RowLayout {
            Layout.fillWidth: true
            visible: panel.prefix.length > 0
            spacing: 8
            Icon { name: "info"; size: 14; color: T.textSec; Layout.alignment: Qt.AlignTop }
            Text {
                Layout.fillWidth: true
                text: "El teléfono debe estar en el WiFi del mismo módem o router que esta " +
                      "PC. En el teléfono, la línea 'Este teléfono: …' debe empezar igual (" +
                      panel.prefix + "). Si no, el teléfono está en otra red (por ejemplo, " +
                      "red de invitados)."
                font.pixelSize: 12; color: T.textSec; wrapMode: Text.WordWrap
            }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: !!panel.cfg.has_network
            spacing: 8
            Icon { name: "lightbulb"; size: 14; color: T.textSec; Layout.alignment: Qt.AlignTop }
            Text {
                Layout.fillWidth: true
                text: "Para que la IP no cambie nunca, reserva esta IP para la PC en el " +
                      "router (reserva DHCP)."
                font.pixelSize: 11; color: T.textSec; wrapMode: Text.WordWrap
            }
        }
    }

    component Banner: Rectangle {
        id: banner
        property string kind: "warning"
        property string text: ""
        Layout.fillWidth: true
        Layout.preferredHeight: bannerText.implicitHeight + 16
        radius: Theme.buttonRadius
        color: kind === "danger" ? T.dangerBg : kind === "info" ? T.infoBg : T.warningBg
        RowLayout {
            anchors { fill: parent; margins: 8 }
            spacing: 8
            Icon { name: banner.kind === "info" ? "info" : "triangle-alert"; size: 16
                   color: banner.kind === "danger" ? T.danger
                        : banner.kind === "info" ? T.accent : T.warning
                   Layout.alignment: Qt.AlignTop }
            Text {
                id: bannerText
                Layout.fillWidth: true
                text: banner.text
                font.pixelSize: 12
                color: banner.kind === "danger" ? T.dangerText
                     : banner.kind === "info" ? T.text : T.warningText
                wrapMode: Text.WordWrap
            }
        }
    }

    component StatusLine: RowLayout {
        id: line
        property string label: ""
        property string value: ""
        property string light: "off"      // ok | warn | bad | off
        property string actionText: ""
        property string actionName: ""
        property bool actionEnabled: true
        signal action()
        Layout.fillWidth: true
        spacing: 8
        Rectangle {
            Layout.preferredWidth: 10
            Layout.preferredHeight: 10
            radius: 5
            color: line.light === "ok" ? T.success
                 : line.light === "warn" ? T.warning
                 : line.light === "bad" ? T.danger : T.textMuted
        }
        Text {
            text: line.label
            font.pixelSize: 12; color: T.textSec
            Layout.preferredWidth: 190
        }
        Text {
            Layout.fillWidth: true
            text: line.value
            font.pixelSize: 12; font.weight: Font.DemiBold
            color: line.light === "bad" ? T.dangerText
                 : line.light === "warn" ? T.warningText : T.text
            wrapMode: Text.WordWrap
        }
        AppButton {
            objectName: line.actionName
            visible: line.actionText.length > 0
            size: "small"
            variant: "secondary"
            text: line.actionText
            enabled: line.actionEnabled
            onClicked: line.action()
        }
    }
}
