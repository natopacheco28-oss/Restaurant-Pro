import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"
import "../components/navigation.js" as Nav

/*
 * Ventana principal — CLEAN MINIMAL UI.
 *
 *  ┌──────────┬──────────────────────────────────────────────┐
 *  │          │ Topbar 64 px (sección · ruta · buscar · avisos · cuenta)
 *  │ Sidebar  ├──────────────────────────────────────────────┤
 *  │ 248 / 76 │ Contenido (margen 24 px, página activa)       │
 *  └──────────┴──────────────────────────────────────────────┘
 *
 * Las páginas se crean la primera vez que se visitan (arranque rápido) y
 * se conservan después. El menú se contrae solo en ventanas angostas.
 */
C.ApplicationWindow {
    id: window
    width: 1440
    height: 900
    minimumWidth: 960
    minimumHeight: 560
    visible: true
    title: "Restaurant Pro — " + Bridge.app_version()
    color: T.bg
    font.pixelSize: Theme.fontBody

    // ---------- navegación ----------
    property string currentKey: "inicio"
    readonly property int currentPage: Nav.indexOf(currentKey)
    readonly property var navOrder: Nav.order
    function navigate(key) {
        if (Nav.indexOf(key) < 0) return
        currentKey = key
    }
    // Compatibilidad: índices de la navegación anterior
    function go(page) {
        if (typeof page === "string") navigate(page)
        else if (page >= 0 && page < Nav.legacy.length) navigate(Nav.legacy[page])
    }
    function pageItem(key) {
        var host = pageRepeater.itemAt(Nav.indexOf(key))
        return host ? host.item : null
    }

    // ---------- menú lateral (expandido / compacto) ----------
    property bool userCompact: !!SettingsCtl.get("ui.sidebar_compact")
    property bool narrowExpanded: false
    readonly property bool narrow: width < Theme.autoCompactBelow
    readonly property bool sidebarCompact: narrow ? !narrowExpanded : userCompact
    onNarrowChanged: narrowExpanded = false
    function toggleSidebar() {
        if (narrow) {
            narrowExpanded = !narrowExpanded
        } else {
            userCompact = !userCompact
            SettingsCtl.set("ui.sidebar_compact", userCompact)
        }
    }

    property string userName: typeof License !== "undefined" && License.sessionUser.length > 0
                              ? License.sessionUser : "Gerente"
    property string pendingUnlockAction: ""

    /* Acción completada tras desbloquear (los botones de Almacén/Catálogo
       SIEMPRE responden). Se usa una CLAVE de acción ("nuevoInsumo", …)
       porque los closures JS guardados en property var de otro objeto
       pierden su scope y lanzan ReferenceError al invocarse. */
    signal unlockCompleted(string action)

    function requireUnlock(action) {
        if (Security.unlocked) {
            window.unlockCompleted(action)
            return
        }
        pendingUnlockAction = action
        lockDialog.open()
    }

    // ---------- búsqueda global (topbar → punto de venta) ----------
    property string globalSearch: ""
    onGlobalSearchChanged: {
        if (globalSearch.length > 0 && currentKey !== "pos")
            navigate("pos")
    }

    readonly property int notificationCount: Alerts.count + Comandas.pendingCount
                                             + Comandas.readyCount

    // ==========================================================
    // Estructura
    // ==========================================================
    RowLayout {
        anchors.fill: parent
        spacing: 0

        AppSidebar {
            id: sidebar
            Layout.fillHeight: true
            Layout.preferredWidth: implicitWidth
            compact: window.sidebarCompact
            currentKey: window.currentKey
            badges: ({
                "pedidos": { count: Comandas.pendingCount + Comandas.readyCount, kind: "accent" },
                "inventario": { count: Alerts.count, kind: "warning" }
            })
            onNavigate: function (key) { window.navigate(key) }
            Behavior on Layout.preferredWidth {
                NumberAnimation { duration: Theme.animSlow; easing.type: Easing.OutCubic }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            AppTopbar {
                id: topbar
                Layout.fillWidth: true
                Layout.preferredHeight: Theme.topbarHeight
                z: 5
                sectionTitle: Nav.info(window.currentKey).label
                breadcrumb: "Restaurant Pro  ›  " + Nav.info(window.currentKey).group
                            + "  ›  " + Nav.info(window.currentKey).label
                sidebarCompact: window.sidebarCompact
                notificationCount: window.notificationCount
                userName: window.userName
                userRole: Security.unlocked ? "Edición desbloqueada" : "Edición bloqueada"
                onToggleSidebar: window.toggleSidebar()
                onSearchRequested: function (text) { window.globalSearch = text }
                onNotificationsClicked: function (anchorItem) {
                    notificationsPopup.parent = anchorItem
                    notificationsPopup.open()
                }
                onAccountClicked: function (anchorItem) {
                    accountMenu.parent = anchorItem
                    accountMenu.popup(anchorItem, anchorItem.width - accountMenu.implicitWidth,
                                      anchorItem.height + 6)
                }
            }

            // ---------- páginas ----------
            Item {
                id: pagesArea
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                StackLayout {
                    id: pages
                    anchors.fill: parent
                    currentIndex: window.currentPage
                    transform: Translate { id: pageShift }

                    Repeater {
                        id: pageRepeater
                        model: Nav.order
                        delegate: PageHost {
                            readonly property string pageKey: modelData
                            property bool visited: false
                            readonly property bool isCurrent: pages.currentIndex === index
                            onIsCurrentChanged: if (isCurrent) visited = true
                            Component.onCompleted: if (isCurrent) visited = true
                            active: visited
                            minContentHeight: pageKey === "configuracion" ? 600 : Theme.pageMinContentHeight
                            sourceComponent: window.pageComponent(pageKey)
                        }
                    }
                }
            }
        }
    }

    function newComanda() { comandaDialog.openDialog() }
    function openCash() { cashDialog.open() }

    function pageComponent(key) {
        switch (key) {
        case "inicio": return dashboardComp
        case "pos": return posComp
        case "pedidos": return ordersComp
        case "mesas": return tablesComp
        case "productos": return productsComp
        case "pastas": return pastasComp
        case "categorias": return categoriesComp
        case "inventario": return inventoryComp
        case "clientes": return customersComp
        case "proveedores": return suppliersComp
        case "compras": return shoppingComp
        case "gastos": return expensesComp
        case "empleados": return employeesComp
        case "reportes": return reportsComp
        case "estadisticas": return statsComp
        case "configuracion": return settingsComp
        case "respaldos": return backupsComp
        case "ayuda": return helpComp
        }
        return null
    }
    Component { id: dashboardComp; DashboardPage { } }
    Component { id: posComp; PosPage { pageSearch: window.globalSearch } }
    Component { id: ordersComp; KitchenPage { } }
    Component { id: tablesComp; TablesPage { } }
    Component { id: productsComp; CatalogPage { } }
    Component { id: categoriesComp; CategoriesPage { } }
    Component { id: pastasComp; PastasPage { } }
    Component { id: inventoryComp; InventoryPage { } }
    Component { id: customersComp; CustomersPage { } }
    Component { id: suppliersComp; SuppliersPage { } }
    Component { id: shoppingComp; ShoppingPage { } }
    Component { id: expensesComp; ExpensesPage { } }
    Component { id: employeesComp; EmployeesPage { } }
    Component { id: reportsComp; ReportsPage { } }
    Component { id: statsComp; StatsPage { } }
    Component { id: settingsComp; SettingsPage { } }
    Component { id: backupsComp; BackupsPage { } }
    Component { id: helpComp; HelpPage { } }

    // Transición discreta entre módulos (opacidad + desplazamiento 8 px)
    onCurrentKeyChanged: pageAnim.restart()
    ParallelAnimation {
        id: pageAnim
        NumberAnimation { target: pages; property: "opacity"; from: 0.35; to: 1
                          duration: Theme.animSlow; easing.type: Easing.OutCubic }
        NumberAnimation { target: pageShift; property: "y"; from: 8; to: 0
                          duration: Theme.animSlow; easing.type: Easing.OutCubic }
    }

    // ==========================================================
    // Notificaciones
    // ==========================================================
    C.Popup {
        id: notificationsPopup
        width: 340
        x: parent ? parent.width - width : 0
        y: parent ? parent.height + 8 : 0
        padding: 0
        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.animFast }
        }
        exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 90 } }
        background: Rectangle {
            radius: 12
            color: T.surface
            border.width: 1
            border.color: T.border
            Rectangle {
                z: -1
                anchors.fill: parent
                anchors.topMargin: 6
                anchors.bottomMargin: -8
                radius: 12
                color: "#1A0F172A"
            }
        }
        contentItem: ColumnLayout {
            spacing: 0
            RowLayout {
                Layout.fillWidth: true
                Layout.margins: 16
                Layout.bottomMargin: 12
                Text {
                    Layout.fillWidth: true
                    text: "Notificaciones"
                    font.pixelSize: Theme.fontSubtitle
                    font.weight: Font.DemiBold
                    color: T.text
                }
                StatusBadge {
                    visible: window.notificationCount > 0
                    text: window.notificationCount + " nuevas"
                    kind: "info"
                    dot: false
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

            Repeater {
                model: [
                    { show: Comandas.pendingCount > 0, icon: "clipboard-list", kind: "accent",
                      title: Comandas.pendingCount + (Comandas.pendingCount === 1
                             ? " pedido pendiente" : " pedidos pendientes"),
                      detail: "Esperando preparación en cocina", key: "pedidos" },
                    { show: Comandas.readyCount > 0, icon: "bell-ring", kind: "success",
                      title: Comandas.readyCount + (Comandas.readyCount === 1
                             ? " pedido listo" : " pedidos listos"),
                      detail: "Listos para entregar al cliente", key: "pedidos" },
                    { show: Alerts.count > 0, icon: "triangle-alert", kind: "warning",
                      title: Alerts.count + (Alerts.count === 1
                             ? " alerta de inventario" : " alertas de inventario"),
                      detail: Alerts.summaryText, key: "inventario" }
                ]
                delegate: C.ItemDelegate {
                    visible: modelData.show
                    Layout.fillWidth: true
                    Layout.preferredHeight: visible ? 64 : 0
                    hoverEnabled: true
                    onClicked: { notificationsPopup.close(); window.navigate(modelData.key) }
                    background: Rectangle { color: parent.hovered ? T.hover : "transparent" }
                    contentItem: RowLayout {
                        spacing: 12
                        Rectangle {
                            Layout.preferredWidth: 34
                            Layout.preferredHeight: 34
                            Layout.leftMargin: 4
                            radius: 17
                            color: modelData.kind === "warning" ? T.warningBg
                                 : modelData.kind === "success" ? T.successBg : T.infoBg
                            Icon {
                                anchors.centerIn: parent
                                name: modelData.icon
                                size: Theme.iconButton
                                color: modelData.kind === "warning" ? T.warningText
                                     : modelData.kind === "success" ? T.success : T.accent
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text {
                                Layout.fillWidth: true
                                text: modelData.title
                                font.pixelSize: Theme.fontBody
                                font.weight: Font.DemiBold
                                color: T.text
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                text: modelData.detail || ""
                                font.pixelSize: Theme.fontSmall
                                color: T.textSec
                                elide: Text.ElideRight
                            }
                        }
                        Icon { name: "chevron-right"; size: 14; color: T.textMuted }
                    }
                }
            }
            EmptyState {
                visible: window.notificationCount === 0
                Layout.fillWidth: true
                Layout.margins: 24
                iconName: "bell"
                title: "Todo en orden"
                detail: "No hay pedidos pendientes ni alertas de inventario."
            }
        }
    }

    // ==========================================================
    // Menú de cuenta
    // ==========================================================
    AppMenu {
        id: accountMenu
        AppMenuItem {
            iconName: Security.unlocked ? "lock" : "lock-open"
            text: Security.unlocked ? "Salir del modo edición" : "Desbloquear edición…"
            onTriggered: Security.unlocked ? Security.lock() : lockDialog.open()
        }
        AppMenuItem {
            iconName: "key-round"
            text: "Cambiar clave maestra…"
            enabled: Security.unlocked
            onTriggered: changePwDialog.open()
        }
        AppMenuSeparator { }
        AppMenuItem { iconName: "banknote"; text: "Caja (abrir / corte)…   F4"
                      onTriggered: cashDialog.open() }
        AppMenuItem { iconName: "clipboard-list"; text: "Nueva comanda…   F2"
                      onTriggered: window.newComanda() }
        AppMenuItem { iconName: "printer"; text: "Imprimir ticket de prueba"
                      enabled: Security.unlocked; onTriggered: window.testPrint() }
        AppMenuItem { iconName: "settings"; text: "Configuración"
                      onTriggered: window.navigate("configuracion") }
        AppMenuSeparator { }
        AppMenuItem { iconName: "log-out"; text: "Cerrar sesión"; danger: true
                      onTriggered: Security.lock() }
    }

    function testPrint() {
        var r = SettingsCtl.test_print()
        window.showToast("Impresión", r.message || (r.ok ? "Enviado a impresora" : "Sin detalle"),
                         r.ok ? "success" : "error")
    }

    // ==========================================================
    // Diálogos globales
    // ==========================================================
    CashDialog { id: cashDialog }
    ComandaDialog { id: comandaDialog }
    LockDialog {
        id: lockDialog
        onClosed: {
            if (Security.unlocked && window.pendingUnlockAction.length > 0) {
                var action = window.pendingUnlockAction
                window.pendingUnlockAction = ""
                window.unlockCompleted(action)
            }
        }
    }
    ChangePasswordDialog { id: changePwDialog }
    // Menú de mantenimiento (Ctrl+P): cambiar clave / restablecer TODO
    HiddenMenuDialog { id: hiddenMenuDialog }
    // Ventana OCULTA del desarrollador: cambia el usuario/clave del negocio
    // para ESTA PC. Solo se abre con la sesión del usuario maestro (nato).
    MasterCredentialsDialog { id: masterCredsDialog }
    // Permiso para el Firewall de Windows (APK): al iniciar, si faltan reglas
    FirewallDialog { id: firewallDialog }
    function openFirewall(status) { firewallDialog.openWith(status || Comandas.firewall) }
    Timer {
        interval: 4000; running: true; repeat: false
        onTriggered: if (typeof Comandas !== "undefined") Comandas.startup_firewall_check()
    }
    // Aviso al iniciar: puerto alterno (5511–5515) u otra copia ya abierta
    Timer {
        interval: 2500; running: true; repeat: false
        onTriggered: {
            if (typeof Comandas === "undefined") return
            var c = Comandas.networkCfg
            if (c.start_error)
                window.showToast("Teléfonos", c.start_error, c.other_instance ? "info" : "error")
            else if (c.port_notice)
                window.showToast("Teléfonos", c.port_notice, "warning")
        }
    }
    Connections {
        target: typeof Comandas !== "undefined" ? Comandas : null
        function onFirewallPrompt(status) {
            if (!firewallDialog.visible) firewallDialog.openWith(status)
        }
    }

    // ==========================================================
    // Notificaciones emergentes (toasts)
    // ==========================================================
    Component { id: toastComp; NotificationToast {} }
    Column {
        id: toastColumn
        anchors { right: parent.right; top: parent.top
                  rightMargin: Theme.pageMargin; topMargin: Theme.topbarHeight + 12 }
        spacing: 8
        z: 60
    }
    function showToast(title, message, kind) {
        var item = toastComp.createObject(toastColumn, {
            toastTitle: title, toastMessage: message, kind: kind || "info" })
        if (item === null) { console.warn("toast:", message); return }
        item.closed.connect(function () { item.destroy() })
    }
    Timer {
        interval: 150; running: true; repeat: false
        onTriggered: Bridge.toast.connect(window.showToast)
    }
    Connections {
        target: Bridge
        function onNavigateTo(page) { window.go(page) }
    }

    // ==========================================================
    // Atajos de teclado
    // ==========================================================
    Shortcut { sequence: "F1"; onActivated: topbar.searchField.forceActiveFocus() }
    Shortcut { sequence: "F2"; onActivated: window.newComanda() }
    Shortcut { sequence: "F4"; onActivated: cashDialog.open() }
    Shortcut { sequence: "Ctrl+B"; onActivated: window.toggleSidebar() }
    // Ctrl+P → menú de mantenimiento: pide la clave maestra (modo edición)
    // y, al desbloquear, abre el menú oculto (cambiar clave / restablecer TODO)
    Shortcut { sequence: "Ctrl+P"; onActivated: window.requireUnlock("openHiddenMenu") }
    // Atajo OCULTO del desarrollador — Ctrl+M — solo con sesión maestra
    Shortcut {
        sequence: "Ctrl+M"
        enabled: typeof License !== "undefined" && License.isMaster
        onActivated: masterCredsDialog.open()
    }
    Shortcut { sequence: "F11"; onActivated: window.visibility === Window.FullScreen
               ? window.showNormal() : window.showFullScreen() }
    Shortcut { sequence: "Ctrl+1"; onActivated: window.navigate("inicio") }
    Shortcut { sequence: "Ctrl+2"; onActivated: window.navigate("pos") }
    Shortcut { sequence: "Ctrl+3"; onActivated: window.navigate("pedidos") }
    Shortcut { sequence: "Ctrl+4"; onActivated: window.navigate("mesas") }
    Shortcut { sequence: "Ctrl+5"; onActivated: window.navigate("productos") }
    Shortcut { sequence: "Ctrl+6"; onActivated: window.navigate("inventario") }
    Shortcut { sequence: "Ctrl+7"; onActivated: window.navigate("clientes") }
    Shortcut { sequence: "Ctrl+8"; onActivated: window.navigate("reportes") }
    Shortcut { sequence: "Ctrl+9"; onActivated: window.navigate("configuracion") }

    Connections {
        target: window.pageItem("pos")
        ignoreUnknownSignals: true
        function onEditPastaOptionsRequested() { window.navigate("pastas") }
    }

    // Tras desbloquear con la clave maestra (Ctrl+P) se abre el menú oculto
    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "openHiddenMenu")
                hiddenMenuDialog.open()
        }
    }
}
