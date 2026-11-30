import QtQuick
import QtQuick.Controls as C
import QtQuick.Dialogs
import QtQuick.Layouts
import "../components"

/*
 * Ajustes en pestañas: Restaurante, Ticket, Almacén, Seguridad,
 * Respaldos y Acerca de. La edición requiere el modo edición (unlocked).
 */
C.Page {
    id: page
    padding: 16
    background: null

    property int innerTab: 0

    function openHiddenMenu() {
        if (!Security.unlocked) {
            Bridge.notify("Herramientas", "Desbloquea la edición primero.", "warning")
            return
        }
        hiddenMenuDialog.open()
    }

    // casilla ligada a un ajuste (carga inicial + guardado al alternar)
    component SettingCheck: C.CheckBox {
        property string settingKey: ""
        enabled: Security.unlocked
        font.pixelSize: 12
        Component.onCompleted: checked = !!SettingsCtl.get(settingKey)
        onToggled: SettingsCtl.set(settingKey, checked)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        SectionHeader {
            Layout.fillWidth: true
            title: "Ajustes"
            subtitle: "Restaurante, ticket, impresión y respaldos"
            AppButton {
                variant: "ghost"
                iconText: "🖨"
                text: "Imprimir ticket de prueba"
                onClicked: {
                    var r = SettingsCtl.test_print()
                    Bridge.notify("Impresión de prueba", r.message || "",
                                  r.ok ? "success" : "error")
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 4
            Repeater {
                model: ["Restaurante", "Ticket", "Almacén", "Seguridad",
                        "Personal", "Cocina / Red", "Respaldos", "Acerca de"]
                delegate: AppButton {
                    variant: page.innerTab === index ? "primary" : "subtle"
                    text: modelData
                    onClicked: page.innerTab = index
                }
            }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: page.innerTab

            // ============ RESTAURANTE ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                title: "Datos del restaurante"
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8
                    Component.onCompleted: {
                        nameField.text = SettingsCtl.get("restaurant.name") || ""
                        sloganField.text = SettingsCtl.get("restaurant.slogan") || ""
                        phoneField.text = SettingsCtl.get("restaurant.phone") || ""
                        addressField.text = SettingsCtl.get("restaurant.address") || ""
                        taxField.text = SettingsCtl.get("restaurant.tax_id") || ""
                        socialField.text = SettingsCtl.get("restaurant.social") || ""
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            spacing: 4
                            Text { text: "Nombre"; font.pixelSize: 12; color: T.textSec }
                            Field { id: nameField; Layout.fillWidth: true
                                    onEditingFinished: SettingsCtl.set("restaurant.name", text) }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            spacing: 4
                            Text { text: "Eslogan"; font.pixelSize: 12; color: T.textSec }
                            Field { id: sloganField; Layout.fillWidth: true
                                    onEditingFinished: SettingsCtl.set("restaurant.slogan", text) }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.preferredWidth: 1
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Teléfono"; font.pixelSize: 12; color: T.textSec }
                            Field { id: phoneField; Layout.fillWidth: true
                                    onEditingFinished: SettingsCtl.set("restaurant.phone", text) }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            spacing: 4
                            Text { text: "Dirección"; font.pixelSize: 12; color: T.textSec }
                            Field { id: addressField; Layout.fillWidth: true
                                    onEditingFinished: SettingsCtl.set("restaurant.address", text) }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.preferredWidth: 1
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "RFC / dato fiscal"; font.pixelSize: 12; color: T.textSec }
                            Field { id: taxField; Layout.fillWidth: true
                                    onEditingFinished: SettingsCtl.set("restaurant.tax_id", text) }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            spacing: 4
                            Text { text: "Redes sociales"; font.pixelSize: 12; color: T.textSec }
                            Field { id: socialField; Layout.fillWidth: true
                                    onEditingFinished: SettingsCtl.set("restaurant.social", text) }
                        }
                    }
                    // ---------- logo del negocio ----------
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 14

                        Rectangle {
                            width: 72; height: 72; radius: 8
                            color: T.fieldBg
                            border.width: 1
                            border.color: T.border
                            Image {
                                anchors.fill: parent
                                anchors.margins: 6
                                source: Bridge.logoUrl
                                fillMode: Image.PreserveAspectFit
                                mipmap: true
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignTop
                            spacing: 6
                            Text {
                                text: "Logo del negocio"
                                font.pixelSize: 12; color: T.textSec
                            }
                            RowLayout {
                                spacing: 8
                                AppButton {
                                    variant: "ghost"
                                    iconText: "🖼"
                                    text: "Elegir logo…"
                                    onClicked: logoFileDialog.open()
                                }
                                AppButton {
                                    variant: "ghost"
                                    iconText: "✕"
                                    text: "Quitar logo"
                                    enabled: Bridge.logoUrl.length > 0
                                    onClicked: Bridge.clear_logo()
                                }
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "Se muestra en la barra principal junto al " +
                                      "nombre del negocio. El ticket se imprime " +
                                      "SOLO con el nombre y los datos (sin logo)."
                                font.pixelSize: 11
                                color: T.textSec
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: "Los cambios se guardan al salir del campo."
                        font.pixelSize: 11
                        color: T.textSec
                        wrapMode: Text.WordWrap
                    }
                }
            }

            // ============ TICKET / IMPRESIÓN ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                title: "Ticket e impresión"
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8
                    Component.onCompleted: {
                        currencyField.text = SettingsCtl.get("ticket.currency") || "$"
                        taxRateField.text = String(SettingsCtl.get("ticket.tax_rate") || 0)
                        tipField.text = String(SettingsCtl.get("ticket.tip_suggested") || 0)
                        footerField.text = SettingsCtl.get("ticket.footer") || ""
                        policiesField.text = SettingsCtl.get("ticket.policies") || ""
                        widthCombo.currentIndex =
                            String(SettingsCtl.get("ticket.width_chars") || 48) === "32" ? 0 : 1
                        autoPrintCheck.checked = !!SettingsCtl.get("ticket.auto_print")
                        showLogoCheck.checked = !!SettingsCtl.get("ticket.show_logo")
                        autoCutCheck.checked = !!SettingsCtl.get("ticket.auto_cut")
                        drawerCheck.checked = !!SettingsCtl.get("ticket.open_drawer")
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Impresora"; font.pixelSize: 12; color: T.textSec }
                            Combo {
                                id: printerCombo
                                Layout.fillWidth: true
                                model: [{ label: "(Predeterminada de Windows)", value: "" }]
                                    .concat(SettingsCtl.printers.rows)
                                textRole: "label"
                                Component.onCompleted: {
                                    var cur = SettingsCtl.get("ticket.printer_name") || ""
                                    for (var i = 0; i < model.length; i++)
                                        if (String(model[i].value) === cur)
                                            currentIndex = i
                                }
                                onActivated: function (idx) {
                                    var v = model[idx] ? model[idx].value : ""
                                    SettingsCtl.set("ticket.printer_name", v)
                                }
                            }
                        }
                        ColumnLayout {
                            Layout.preferredWidth: 200
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Papel"; font.pixelSize: 12; color: T.textSec }
                            Combo {
                                id: widthCombo
                                Layout.fillWidth: true
                                model: [
                                    { label: "58 mm (32 columnas)", value: 32 },
                                    { label: "80 mm (48 columnas)", value: 48 }
                                ]
                                textRole: "label"
                                onActivated: function (idx) {
                                    SettingsCtl.set("ticket.width_chars",
                                                    model[idx].value)
                                }
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Moneda"; font.pixelSize: 12; color: T.textSec }
                            Field { id: currencyField; Layout.fillWidth: true
                                    onEditingFinished: SettingsCtl.set("ticket.currency", text) }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Impuesto %"; font.pixelSize: 12; color: T.textSec }
                            Field { id: taxRateField; Layout.fillWidth: true
                                    validator: DoubleValidator { bottom: 0; top: 100; decimals: 2 }
                                    onEditingFinished: SettingsCtl.set("ticket.tax_rate", Number(text || 0)) }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Propina sugerida %"; font.pixelSize: 12; color: T.textSec }
                            Field { id: tipField; Layout.fillWidth: true
                                    validator: DoubleValidator { bottom: 0; top: 100; decimals: 2 }
                                    onEditingFinished: SettingsCtl.set("ticket.tip_suggested", Number(text || 0)) }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Pie del ticket"; font.pixelSize: 12; color: T.textSec }
                            Field { id: footerField; Layout.fillWidth: true
                                    onEditingFinished: SettingsCtl.set("ticket.footer", text) }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Políticas"; font.pixelSize: 12; color: T.textSec }
                            Field { id: policiesField; Layout.fillWidth: true
                                    onEditingFinished: SettingsCtl.set("ticket.policies", text) }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 18
                        SettingCheck { id: autoPrintCheck; settingKey: "ticket.auto_print"
                                       text: "Imprimir al cobrar" }
                        SettingCheck { id: showLogoCheck; settingKey: "ticket.show_logo"
                                       text: "Mostrar logo" }
                        SettingCheck { id: autoCutCheck; settingKey: "ticket.auto_cut"
                                       text: "Corte automático" }
                        SettingCheck { id: drawerCheck; settingKey: "ticket.open_drawer"
                                       text: "Abrir cajón" }
                    }
                }
            }

            // ============ ALMACÉN ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                title: "Almacén"
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8
                    Component.onCompleted: {
                        warnField.text = String(SettingsCtl.get("inventory.warning_days") || 7)
                        staleField.text = String(SettingsCtl.get("inventory.stale_days") || 30)
                        alertField.text = String(SettingsCtl.get("inventory.alert_interval_min") || 30)
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Días de aviso de caducidad"; font.pixelSize: 12; color: T.textSec }
                            Field { id: warnField; Layout.fillWidth: true
                                    validator: IntValidator { bottom: 0; top: 365 }
                                    onEditingFinished: SettingsCtl.set("inventory.warning_days", Number(text || 0)) }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Días para considerar obsoleto"; font.pixelSize: 12; color: T.textSec }
                            Field { id: staleField; Layout.fillWidth: true
                                    validator: IntValidator { bottom: 1; top: 365 }
                                    onEditingFinished: SettingsCtl.set("inventory.stale_days", Number(text || 0)) }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text { text: "Revisión de alertas (minutos)"; font.pixelSize: 12; color: T.textSec }
                            Field { id: alertField; Layout.fillWidth: true
                                    validator: IntValidator { bottom: 1; top: 1440 }
                                    onEditingFinished: SettingsCtl.set("inventory.alert_interval_min", Number(text || 0)) }
                        }
                    }
                }
            }

            // ============ SEGURIDAD ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                title: "Seguridad"
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 10
                    Text {
                        Layout.fillWidth: true
                        text: Security.unlocked
                              ? "Modo edición ACTIVO. Recuerda salir al terminar."
                              : "El modo edición protege inventario, catálogo y ajustes."
                        font.pixelSize: 13
                        color: Security.unlocked ? T.success : T.textSec
                        wrapMode: Text.WordWrap
                    }
                    RowLayout {
                        spacing: 8
                        AppButton {
                            text: Security.unlocked ? "Salir del modo edición"
                                                    : "Desbloquear edición…"
                            onClicked: Security.unlocked ? Security.lock()
                                                         : lockDialog.open()
                        }
                        AppButton {
                            variant: "ghost"
                            text: "Cambiar clave maestra…"
                            enabled: Security.unlocked
                            onClicked: changePwDialog.open()
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 1
                        color: T.border
                    }

                    Text {
                        Layout.fillWidth: true
                        text: "Puntos de fidelidad"
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        color: T.text
                    }
                    Text {
                        Layout.fillWidth: true
                        text: "Por cada $100 de compra el cliente gana 1 punto " +
                              "(1 punto = $1). El cliente se registra en " +
                              "automático al crear la comanda o al cobrar; el " +
                              "ticket muestra cuántos puntos ganó y su balance."
                        font.pixelSize: 12
                        color: T.textSec
                        wrapMode: Text.WordWrap
                    }
                    RowLayout {
                        spacing: 10
                        AppButton {
                            id: loyaltyToggle
                            property bool on: SettingsCtl.loyaltyEnabled
                            text: on ? "ACTIVADO — apagar" : "APAGADO — activar"
                            variant: on ? "primary" : "subtle"
                            onClicked: {
                                var nuevo = !loyaltyToggle.on
                                SettingsCtl.set("loyalty.enabled", nuevo)
                                Bridge.notify("Puntos de fidelidad",
                                    nuevo ? "Activado: cada $100 de compra = 1 punto ($1)."
                                          : "Desactivado: no se acumulan puntos.",
                                    "success")
                            }
                        }
                        Text {
                            text: SettingsCtl.loyaltyEnabled
                                  ? "● Los puntos se acumulan ahora"
                                  : "○ Sin acumulación de puntos"
                            font.pixelSize: 12
                            color: SettingsCtl.loyaltyEnabled ? T.success : T.textSec
                        }
                    }
                }
            }

            // ===== PERSONAL (usuarios mesero/cocina con PIN para la APK) =====
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                title: "Personal — usuarios de la APK (meseros y cocina)"
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 10

                    Text {
                        Layout.fillWidth: true
                        text: "Crea aquí los usuarios de la APK con su rol: " +
                              "al abrir la APK por primera vez el usuario " +
                              "elige si es MESERO (envía comandas) o COCINA " +
                              "(recibe las órdenes) e inicia sesión con " +
                              "nombre + PIN si está dado de alta aquí " +
                              "(funciona por WiFi o Ethernet). Al cobrar " +
                              "escoges quién atendió y el ticket imprime su " +
                              "nombre. El ícono de basurero ELIMINA al " +
                              "usuario de forma permanente."
                        font.pixelSize: 12
                        color: T.textSec
                        wrapMode: Text.WordWrap
                    }

                    Item {
                        Layout.fillWidth: true
                        implicitHeight: 62

                        ColumnLayout {
                            id: nameCol
                            anchors {
                                left: parent.left; top: parent.top; bottom: parent.bottom
                                right: pinCol.left; rightMargin: 10
                            }
                            spacing: 4
                            Text { text: "Nombre del usuario"; font.pixelSize: 12; color: T.textSec }
                            Field {
                                id: waiterName
                                objectName: "waiterNameField"
                                Layout.fillWidth: true
                                placeholderOverride: "Ej. Ana López"
                            }
                        }
                        ColumnLayout {
                            id: pinCol
                            anchors {
                                right: roleCol.left; rightMargin: 10
                                top: parent.top; bottom: parent.bottom
                            }
                            width: 170
                            spacing: 4
                            Text { text: "PIN (opcional, 4–6 dígitos)"; font.pixelSize: 12; color: T.textSec }
                            Field {
                                id: waiterPin
                                objectName: "waiterPinField"
                                Layout.fillWidth: true
                                placeholderOverride: "Ej. 1234"
                                validator: IntValidator { bottom: 0; top: 999999 }
                            }
                        }
                        ColumnLayout {
                            id: roleCol
                            anchors {
                                right: addBtn.left; rightMargin: 10
                                top: parent.top; bottom: parent.bottom
                            }
                            width: 130
                            spacing: 4
                            Text { text: "Rol"; font.pixelSize: 12; color: T.textSec }
                            Combo {
                                id: waiterRole
                                objectName: "waiterRoleCombo"
                                Layout.fillWidth: true
                                model: ["Mesero", "Cocina"]
                            }
                        }
                        AppButton {
                            id: addBtn
                            anchors {
                                right: parent.right; verticalCenter: parent.verticalCenter
                            }
                            text: "＋ Agregar"
                            onClicked: {
                                var r = Waiters.add_waiter(waiterName.text.trim(),
                                                           waiterPin.text.trim(),
                                                           waiterRole.currentIndex === 1
                                                                   ? "cocina"
                                                                   : "mesero")
                                Bridge.notify("Personal", r.message || "",
                                              r.ok ? "success" : "error")
                                if (r.ok) {
                                    waiterName.text = ""
                                    waiterPin.text = ""
                                }
                            }
                        }
                    }

                    Text {
                        text: "Personal registrado (" + Waiters.waiters.count + ")"
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        color: T.text
                    }

                    DataTable {
                        id: waitersTable
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: Waiters.waiters
                        columns: [
                            { title: "Usuario", role: "name", w: 2.2 },
                            { title: "Rol", role: "roleLabel", w: 1 },
                            { title: "PIN", role: "has_pin", w: 0.9, type: "badge" },
                            { title: "Activo", role: "active", w: 0.9, type: "badge" },
                            { title: "", w: 1, type: "actions", act: "edit" },
                            { title: "", w: 1, type: "actions", act: "delete" }
                        ]
                        onActionClicked: function (index, act) {
                            var row = Waiters.waiters.rows[index]
                            if (!row) return
                            if (act === "edit") {
                                waiterEditDialog.openFor(row.id, row.name,
                                                         row.has_pin, row.role)
                            } else if (act === "delete") {
                                waiterDeleteDialog.openFor(row.id, row.name,
                                                           row.roleLabel)
                            }
                        }
                    }
                }
            }

            // ============ COCINA / RED (comandas de meseros) ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                title: "Cocina / Red — comandas de meseros"
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 12

                    Text {
                        Layout.fillWidth: true
                        text: "La APK inicia sesión con los usuarios que creas " +
                              "en Ajustes → Personal: los meseros envían sus " +
                              "comandas y cocina recibe las órdenes. Funciona " +
                              "por WiFi o Ethernet (usa la IP de la red a la " +
                              "que esté conectada la tablet)."
                        font.pixelSize: 12
                        color: T.textSec
                        wrapMode: Text.WordWrap
                    }

                    RowLayout {
                        spacing: 10
                        Text { text: "Servidor de comandas:"
                               font.pixelSize: 13; color: T.text }
                        AppButton {
                            id: netToggle
                            property bool on: Comandas.networkCfg.running
                            text: on ? "ACTIVO — detener" : "APAGADO — activar"
                            variant: on ? "primary" : "subtle"
                            onClicked: {
                                SettingsCtl.set("comandas.enabled", !on)
                                var r = Comandas.restart_server()
                                Bridge.notify("Cocina / Red", r.message || "",
                                              r.ok ? "success" : "error")
                            }
                        }
                        Text {
                            text: "Pendientes ahora: " + Comandas.pendingCount
                            font.pixelSize: 12; color: T.textSec
                        }
                    }

                    RowLayout {
                        spacing: 10
                        Text { text: "Puerto:"
                               font.pixelSize: 13; color: T.text }
                        Field {
                            id: portField
                            Layout.preferredWidth: 100
                            text: String(Comandas.networkCfg.port)
                            validator: IntValidator { bottom: 1024; top: 65535 }
                            onEditingFinished: {
                                SettingsCtl.set("comandas.port",
                                                parseInt(text || "5510"))
                                Comandas.restart_server()
                            }
                        }
                        Text { text: "IPs de este PC (Ethernet/WiFi):"
                               font.pixelSize: 13; color: T.text }
                        Text {
                            text: {
                                var ips = Comandas.networkCfg.ips
                                return (ips && ips.length > 0)
                                        ? ips.join("   ·   ")
                                        : String(Comandas.networkCfg.ip)
                            }
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                            color: T.accent
                        }
                    }

                    RowLayout {
                        spacing: 10
                        Text { text: "PIN de seguridad (opcional):"
                               font.pixelSize: 13; color: T.text }
                        Field {
                            id: tokenField
                            Layout.preferredWidth: 220
                            text: Comandas.networkCfg.token
                            onEditingFinished: {
                                SettingsCtl.set("comandas.token", text.trim())
                                Comandas.restart_server()
                            }
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Si defines un PIN, la APK debe enviarlo en " +
                                  "cada petición (\"token\")."
                            font.pixelSize: 11; color: T.textSec
                            wrapMode: Text.WordWrap
                        }
                    }

                    // ---------- dispositivos APK conectados ----------
                    Text { text: "Dispositivos APK conectados (últimos 2 min)"
                           font.pixelSize: 13; font.weight: Font.DemiBold; color: T.text }
                    Text {
                        Layout.fillWidth: true
                        visible: Comandas.devices.count === 0
                        text: "Aún no se conecta ningún equipo. Cuando la APK " +
                              "(Android) se abra y elija su rol, aparecerá aquí."
                        font.pixelSize: 12; color: T.textSec
                        wrapMode: Text.WordWrap
                    }
                    ListView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.min(Comandas.devices.count * 26, 78)
                        visible: Comandas.devices.count > 0
                        clip: true
                        model: Comandas.devices
                        delegate: RowLayout {
                            width: parent.width
                            spacing: 12
                            Text { text: model.role ? model.role.toUpperCase() : "?"
                                   font.pixelSize: 11; font.weight: Font.DemiBold
                                   color: model.role === "mesero" ? T.accent : T.success
                                   Layout.preferredWidth: 70 }
                            Text { text: model.name || "(sin nombre)"
                                   font.pixelSize: 12; color: T.text
                                   Layout.preferredWidth: 140 }
                            Text { text: model.ip
                                   font.pixelSize: 12; color: T.textSec }
                        }
                    }

                    // ---------- mesas compartidas ----------
                    Text { text: "Mesas del restaurante (compartidas con la APK)"
                           font.pixelSize: 13; font.weight: Font.DemiBold; color: T.text }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Field {
                            id: newTableName
                            Layout.preferredWidth: 170
                            placeholderOverride: "Nombre de mesa"
                        }
                        Field {
                            id: newTableSeats
                            Layout.preferredWidth: 60
                            validator: IntValidator { bottom: 1; top: 30 }
                            text: "4"
                        }
                        AppButton {
                            iconText: "＋"
                            text: "Agregar mesa"
                            enabled: newTableName.text.trim().length > 0
                            onClicked: {
                                var r = Comandas.add_table(
                                    newTableName.text.trim(),
                                    parseInt(newTableSeats.text || "4"))
                                Bridge.notify("Mesas", r.message || "",
                                              r.ok ? "success" : "error")
                                if (r.ok) newTableName.text = ""
                            }
                        }
                        Text {
                            Layout.fillWidth: true
                            text: Comandas.tables.count + " mesas"
                            font.pixelSize: 12; color: T.textSec
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                    ListView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.min(Comandas.tables.count * 30, 132)
                        clip: true
                        model: Comandas.tables
                        delegate: RowLayout {
                            width: parent.width
                            spacing: 10
                            Rectangle {
                                width: 26; height: 26; radius: 13
                                color: T.accent; opacity: 0.12
                                Text { anchors.centerIn: parent; text: model.id
                                       font.pixelSize: 11; color: T.accent }
                            }
                            Text { text: model.name; font.pixelSize: 13
                                   font.weight: Font.DemiBold; color: T.text
                                   Layout.preferredWidth: 150 }
                            Text { text: model.seats + " lugares"
                                   font.pixelSize: 12; color: T.textSec }
                            IconButton {
                                width: 24; height: 24; glyph: "🗑"
                                tip: "Eliminar mesa"
                                glyphColor: T.danger
                                onClicked: Comandas.remove_table(model.id)
                            }
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: "Protocolo para la APK (JSON una línea por petición, " +
                              "puerto configurable). Al abrir, la APK elige su rol " +
                              "— «mesero» envía comandas y gestiona mesas; «cocina» " +
                              "las recibe y avanza. El MENÚ se administra solo desde " +
                              "esta PC y la APK lo lee (acción menu):\n" +
                              "{\"action\": \"register_device\", \"role\": " +
                              "\"mesero|cocina\", \"device_name\": \"Moto 1\"}\n" +
                              "{\"action\": \"ping\", \"role\": \"mesero\"}\n" +
                              "{\"action\": \"menu\"}  /  {\"action\": " +
                              "\"categories\"}\n" +
                              "{\"action\": \"tables\"}  /  {\"action\": " +
                              "\"add_table\", \"name\": \"Mesa 6\", \"seats\": 4}\n" +
                              "{\"action\": \"new_comanda\", \"role\": " +
                              "\"mesero\", \"waiter\": \"Juan\", \"table\": " +
                              "\"Mesa 5\", \"items\": [{\"name\": \"Tacos\", " +
                              "\"qty\": 2, \"note\": \"sin cebolla\"}]}\n" +
                              "{\"action\": \"comandas\", \"role\": \"cocina\", " +
                              "\"since_id\": 0, \"exclude_delivered\": true}\n" +
                              "{\"action\": \"set_status\", \"id\": 3, " +
                              "\"status\": \"en_preparacion|lista|entregada\"}"
                        font.pixelSize: 11
                        font.family: "Consolas"
                        color: T.textSec
                        wrapMode: Text.WordWrap
                    }
                }
            }

            // ============ RESPALDOS ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                title: "Respaldos"
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        AppButton {
                            iconText: "💾"
                            text: "Crear respaldo ahora"
                            enabled: Security.unlocked
                            onClicked: {
                                var r = SettingsCtl.backup_now()
                                Bridge.notify("Respaldos", r.message || "",
                                              r.ok ? "success" : "error")
                            }
                        }
                    }
                    DataTable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: SettingsCtl.backups
                        columns: [
                            { title: "Archivo", role: "name", w: 3 },
                            { title: "Tamaño (KB)", role: "size_kb", w: 1.2, fmt: "int", align: "right" },
                            { title: "", role: "path", w: 1.2, type: "actions", act: "edit" }
                        ]
                        onActionClicked: function (index, act) {
                            if (act === "edit")
                                restoreDialog.openFor(SettingsCtl.backups.rows[index].name,
                                                      SettingsCtl.backups.rows[index].path)
                        }
                    }
                }
            }

            // ============ ACERCA DE ============
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                title: "Acerca de"
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 10

                    Item { Layout.fillHeight: true }
                    Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                           text: "Restaurante Pro V" + Bridge.app_version()
                           font.pixelSize: 22; font.weight: Font.Bold; color: T.text }
                    Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                           text: "Software administrador de restaurantes"
                           font.pixelSize: 14; color: T.textSec }
                    Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                           text: "Desarrollado por Nathanael Pacheco"
                           font.pixelSize: 13; color: T.textSec }

                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 6
                        WhatsAppIcon { width: 15; height: 15 }
                        Text {
                            text: "Contáctanos al 986-110-7921 para soporte " +
                                  "técnico o desarrollo de aplicaciones a tu medida"
                            font.pixelSize: 13; color: T.text
                        }
                    }
                    Text { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                           text: "Datos en la carpeta «data» junto al programa; " +
                                 "respaldos en «backups»."
                           font.pixelSize: 11; color: T.textSec }
                    Item { Layout.fillHeight: true }
                }
            }
        }
    }

    LockDialog { id: lockDialog }
    ChangePasswordDialog { id: changePwDialog }
    HiddenMenuDialog { id: hiddenMenuDialog }

    ConfirmDialog {
        id: restoreDialog
        property string targetPath: ""
        function openFor(name, path) {
            targetPath = path
            message = "¿Restaurar el respaldo \"" + name + "\"? La base de " +
                      "datos actual se sobrescribirá (se crea respaldo previo)."
            open()
        }
        onConfirmed: {
            var r = SettingsCtl.restore_backup(targetPath)
            Bridge.notify("Respaldos", r.message || "", r.ok ? "success" : "error")
        }
    }
    FileDialog {
        id: logoFileDialog
        nameFilters: ["Imágenes (*.png *.jpg *.jpeg *.bmp *.webp *.ico)"]
        onAccepted: Bridge.set_logo(selectedFile.toString())
    }

    WaiterEditDialog { id: waiterEditDialog }
    ConfirmDialog {
        id: waiterDeleteDialog
        property int targetId: 0
        function openFor(id, name, roleLabel) {
            targetId = id
            var n = Waiters.history_count(id)
            message = "ELIMINAR a «" + name + "» (" + roleLabel
                    + ")? Se borrará de la APK y no podrá iniciar sesión. "
                    + "También se eliminarán en automático las comandas que "
                    + "creó desde la APK" + (n > 0 ? " (" + n + " comanda"
                    + (n === 1 ? "" : "s") + ")" : " (no tiene)")
                    + ". Las comandas de otros, las creadas en la PC y las "
                    + "ventas cobradas no se tocan. ¿Continuar?"
            open()
        }
        onConfirmed: {
            var r = Waiters.delete_waiter(targetId)
            Bridge.notify("Personal", r.message || "",
                          r.ok ? "success" : "error")
        }
    }
}
