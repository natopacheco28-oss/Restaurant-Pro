import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/* «Conexión con el teléfono»: la IP REAL de esta PC (WiFi o Ethernet) en
   grande, las otras direcciones reales plegadas y un semáforo de lo que
   puede impedir que el teléfono la encuentre. Nunca muestra IP de
   adaptadores virtuales (WSL, Hyper-V, VPN…): ni siquiera llegan aquí.
   Se actualiza solo cada 5 s (cambio de WiFi, cable, IP nueva). */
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
    property var disc: cfg.discovery || ({})
    property var fwSt: Comandas.firewall
    property bool showOthers: false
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

        // ---- la IP principal, grande ----
        ColumnLayout {
            visible: !!panel.cfg.has_network
            Layout.fillWidth: true
            spacing: 2
            Text {
                objectName: "phoneMainIp"
                Layout.fillWidth: true
                text: (panel.cfg.ip || "") + " : " + (panel.cfg.port || 5510)
                font.pixelSize: 30
                font.weight: Font.DemiBold
                color: T.text
            }
            RowLayout {
                spacing: 8
                Text {
                    text: "(" + (panel.cfg.kindLabel || "Red") + ")"
                    font.pixelSize: 13; color: T.textSec
                }
                StatusBadge {
                    visible: !!panel.cfg.ip_confirmed
                    text: "Verificada: un teléfono ya se conectó"
                    kind: "success"
                }
            }
        }
        Banner {
            visible: !panel.cfg.has_network
            kind: "warning"
            text: "Esta PC no está conectada al WiFi o cable del restaurante."
        }
        Text {
            objectName: "noNetworkHint"
            visible: !panel.cfg.has_network && (panel.cfg.no_network_hint || "").length > 0
            Layout.fillWidth: true
            Layout.leftMargin: 4
            wrapMode: Text.WordWrap
            text: panel.cfg.no_network_hint || ""
            font.pixelSize: 12
            color: T.textSec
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

        // ---- otras direcciones reales (plegado) ----
        ColumnLayout {
            visible: panel.others.length > 0
            Layout.fillWidth: true
            spacing: 4
            MouseArea {
                objectName: "othersToggle"
                Layout.fillWidth: true
                Layout.preferredHeight: 24
                cursorShape: Qt.PointingHandCursor
                onClicked: panel.showOthers = !panel.showOthers
                RowLayout {
                    anchors.fill: parent
                    spacing: 6
                    Icon { name: panel.showOthers ? "chevron-down" : "chevron-right"
                           size: 14; color: T.textSec }
                    Text {
                        Layout.fillWidth: true
                        text: "Otras direcciones de esta PC (" + panel.others.length + ")"
                        font.pixelSize: 12; color: T.textSec
                    }
                }
            }
            Repeater {
                model: panel.showOthers ? panel.others : []
                delegate: RowLayout {
                    objectName: "otherIpRow"
                    Layout.fillWidth: true
                    Layout.leftMargin: 20
                    spacing: 8
                    Icon { name: modelData.kind === "wifi" ? "wifi"
                               : modelData.kind === "ethernet" ? "ethernet-port" : "network"
                           size: 14; color: T.accent }
                    Text {
                        text: modelData.ip + " : " + (panel.cfg.port || 5510)
                        font.pixelSize: 13; font.weight: Font.DemiBold; color: T.text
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
        StatusLine {
            objectName: "lightMdns"
            label: "Detección automática (mDNS)"
            light: panel.disc.state === "published" ? "ok" : "warn"
            value: panel.disc.state === "published"
                   ? "Activa en " + ((panel.disc.addresses || [])[0] || "")
                   : "No disponible (el teléfono la buscará igual por escaneo)"
        }

        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: T.border }

        RowLayout {
            Layout.fillWidth: true
            visible: panel.prefix.length > 0
            spacing: 8
            Icon { name: "info"; size: 14; color: T.textSec; Layout.alignment: Qt.AlignTop }
            Text {
                Layout.fillWidth: true
                text: "En el teléfono, la línea 'Este teléfono: …' debe empezar igual (" +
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
