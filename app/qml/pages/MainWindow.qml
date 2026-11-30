import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Ventana principal: barra superior (menú, búsqueda global, título, tema,
 * campana de alertas, usuario) + navegación lateral + páginas con transición.
 */
C.ApplicationWindow {
    id: window
    width: 1280
    height: 800
    minimumWidth: 1100
    minimumHeight: 700
    visible: true
    title: "Restaurant Pro — " + Bridge.app_version()
    color: T.bg

    // ---------- página activa ----------
    property int currentPage: 0            // 0 Ventas, 1 Catálogo, 2 Clientes,
                                           // 3 Almacén, 4 Compras, 5 Estadísticas,
                                           // 6 Cocina, 7 Ajustes
    function go(page) { currentPage = page; }

    property string userName: "Gerente"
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

    // ---------- búsqueda global (topbar → POS) ----------
    property string globalSearch: ""
    onGlobalSearchChanged: {
        if (currentPage !== 0 && globalSearch.length > 0)
            currentPage = 0
        posPage.pageSearch = globalSearch
    }

    // ---------- topbar ----------
    Rectangle {
        id: topbar
        anchors { top: parent.top; left: parent.left; right: parent.right }
        height: Theme.topbarHeight
        color: T.topbar

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            spacing: 8

            IconButton {
                glyph: "☰"
                tip: "Menú"
                glyphColor: T.topbarText
                onClicked: mainMenu.popup()
            }
            Item {
                Layout.preferredWidth: 28
                Layout.preferredHeight: 28
                Image {
                    anchors.fill: parent
                    source: Bridge.logoUrl
                    fillMode: Image.PreserveAspectFit
                    mipmap: true
                    visible: Bridge.logoUrl.length > 0 && status === Image.Ready
                }
                Text {
                    anchors.centerIn: parent
                    text: "🔍"
                    font.pixelSize: 15
                    color: T.topbarText
                    visible: Bridge.logoUrl.length === 0
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: { window.go(0); searchField.forceActiveFocus(); }
                }
            }

            Text {
                text: Bridge.businessName.length > 0
                      ? Bridge.businessName : "Restaurant Pro"
                font.pixelSize: 16
                font.weight: Font.DemiBold
                color: T.topbarText
                Layout.leftMargin: 4
                Layout.maximumWidth: 420
                elide: Text.ElideRight
            }

            Rectangle {
                width: 340
                height: 36
                radius: 6
                color: Qt.darker(T.topbar, 1.35)
                border.width: searchField.activeFocus ? 2 : 1
                border.color: searchField.activeFocus ? T.accent : Qt.lighter(T.topbar, 1.35)
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 4
                    spacing: 4
                    Text { text: "🔍"; font.pixelSize: 13; color: T.topbarText; opacity: 0.7 }
                    C.TextField {
                        id: searchField
                        Layout.fillWidth: true
                        placeholderText: "Buscar producto…  (F1)"
                        font.pixelSize: 13
                        color: T.topbarText
                        placeholderTextColor: Qt.lighter(T.topbar, 1.7)
                        background: null
                        verticalAlignment: TextInput.AlignVCenter
                        onTextChanged: window.globalSearch = text
                    }
                    IconButton {
                        visible: searchField.text.length > 0
                        glyph: "✕"
                        glyphColor: T.topbarText
                        onClicked: searchField.clear()
                    }
                }
            }

            IconButton {
                glyph: T.isDark ? "☀" : "☾"
                tip: T.isDark ? "Cambiar a tema claro" : "Cambiar a tema oscuro"
                glyphColor: T.topbarText
                onClicked: T.set_theme(T.isDark ? "light" : "dark")
            }
            IconButton {
                glyph: "🔔"
                tip: Alerts.count > 0 ? Alerts.count + " alertas de almacén" : "Sin alertas"
                glyphColor: T.topbarText
                onClicked: window.go(3)
                Rectangle {
                    visible: Alerts.count > 0
                    width: 16; height: 16; radius: 8
                    anchors { top: parent.top; right: parent.right; topMargin: 1; rightMargin: 1 }
                    color: T.danger
                    Text { anchors.centerIn: parent; text: Alerts.count > 9 ? "9+" : Alerts.count
                           font.pixelSize: 10; color: "#FFFFFF"; font.weight: Font.Bold }
                }
            }

            // Letrero fijo: ESTA PC es la máquina principal (master) de las
            // APK Android. No abre menú ni opciones.
            Rectangle {
                width: masterRow.implicitWidth + 24
                height: 36
                radius: 6
                color: Qt.darker(T.topbar, 1.35)
                border.width: 1
                border.color: Qt.lighter(T.topbar, 1.35)
                Row {
                    id: masterRow
                    anchors.centerIn: parent
                    spacing: 8
                    Text {
                        text: "🏪"
                        font.pixelSize: 14
                        anchors.verticalCenter: parent.verticalCenter
                    }
                    Text {
                        text: "Caja Maestra"
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        color: T.topbarText
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#000000"; opacity: 0.25 }
    }

    // ---------- menús ----------
    C.Menu {
        id: mainMenu
        width: 240
        C.MenuItem { text: "Caja…"; onTriggered: cashDialog.open() }
        C.MenuItem { text: "Nueva comanda…  (F2)"; onTriggered: { window.go(0); comandaDialog.open(); } }
        C.MenuSeparator { }
        C.MenuItem { text: "Imprimir ticket de prueba"; enabled: Security.unlocked
                     onTriggered: window.testPrint() }
        C.MenuItem { text: "Historial de respaldos"; enabled: Security.unlocked
                     onTriggered: window.go(7) }
    }
    C.Menu {
        id: userMenu
        visible: false
        width: 240
        C.MenuItem {
            text: Security.unlocked ? "Salir del modo edición" : "Desbloquear edición…"
            onTriggered: Security.unlocked ? Security.lock() : lockDialog.open()
        }
        C.MenuItem { text: "Cambiar clave maestra…"; enabled: Security.unlocked
                     onTriggered: changePwDialog.open() }
        C.MenuSeparator { }
        C.MenuItem { text: "Cerrar sesión"; onTriggered: Security.lock() }
    }

    function testPrint() {
        var r = SettingsCtl.test_print()
        window.showToast("Impresión", r.message || (r.ok ? "Enviado a impresora" : "Sin detalle"),
                         r.ok ? "success" : "error")
    }

    // ---------- navegación lateral ----------
    RowLayout {
        anchors { top: topbar.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
        spacing: 0

        Rectangle {
            id: navRail
            Layout.preferredWidth: Theme.navWidth
            Layout.fillHeight: true
            color: T.surface

            ColumnLayout {
                anchors.fill: parent
                anchors.topMargin: 10
                spacing: 2

                Repeater {
                    model: ListModel {
                        ListElement { glyph: "🛒"; label: "Ventas" }
                        ListElement { glyph: "🍽"; label: "Catálogo" }
                        ListElement { glyph: "👥"; label: "Clientes" }
                        ListElement { glyph: "📦"; label: "Almacén" }
                        ListElement { glyph: "🧾"; label: "Compras" }
                        ListElement { glyph: "📊"; label: "Estadísticas" }
                        ListElement { glyph: "🍳"; label: "Cocina" }
                        ListElement { glyph: "⚙"; label: "Ajustes" }
                    }
                    delegate: Item {
                        id: navItem
                        Layout.fillWidth: true
                        Layout.preferredHeight: 62
                        readonly property bool activeNav: window.currentPage === index
                        Rectangle {
                            anchors.fill: parent
                            color: navItem.activeNav ? Qt.rgba(0.145, 0.388, 0.921, 0.12)
                                 : navMouse.containsMouse ? T.border : "transparent"
                            Behavior on color { ColorAnimation { duration: 110 } }
                        }
                        Rectangle {
                            width: 3; height: 32; radius: 1.5
                            anchors { left: parent.left; verticalCenter: parent.verticalCenter }
                            color: T.accent
                            visible: navItem.activeNav
                        }
                        Column {
                            anchors.centerIn: parent
                            spacing: 3
                            Text { anchors.horizontalCenter: parent.horizontalCenter; text: model.glyph
                                   font.pixelSize: 18; color: navItem.activeNav ? T.accent : T.textSec }
                            Text { anchors.horizontalCenter: parent.horizontalCenter; text: model.label
                                   font.pixelSize: 11
                                   font.weight: navItem.activeNav ? Font.DemiBold : Font.Normal
                                   color: navItem.activeNav ? T.accent : T.textSec }
                        }
                        MouseArea {
                            id: navMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: window.go(index)
                        }
                    }
                }
                Item { Layout.fillHeight: true }
            }
        }

        // ---------- páginas ----------
        StackLayout {
            id: pages
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: window.currentPage

            PosPage { id: posPage }
            CatalogPage { id: catalogPage }
            CustomersPage { id: customersPage }
            InventoryPage { id: inventoryPage }
            ShoppingPage { id: shoppingPage }
            StatsPage { id: statsPage }
            KitchenPage { id: kitchenPage }
            SettingsPage { id: settingsPage }
        }
    }

    onCurrentPageChanged: fadeArea.restart()
    SequentialAnimation {
        id: fadeArea
        NumberAnimation { target: pages; property: "opacity"; from: 1; to: 0.6; duration: 60 }
        NumberAnimation { target: pages; property: "opacity"; from: 0.6; to: 1; duration: 100; easing.type: Easing.OutCubic }
    }

    // ---------- diálogos globales ----------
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
    // Ventana OCULTA del desarrollador: cambia el usuario/clave del negocio
    // para ESTA PC. Solo se abre con la sesión del usuario maestro (nato).
    MasterCredentialsDialog { id: masterCredsDialog }

    // ---------- toasts ----------
    Component { id: toastComp; Toast {} }
    Column {
        id: toastColumn
        anchors { right: parent.right; top: topbar.bottom; rightMargin: 16; topMargin: 12 }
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

    // ---------- atajos ----------
    Shortcut { sequence: "F1"; onActivated: { window.go(0); searchField.forceActiveFocus() } }
    Shortcut { sequence: "F2"; onActivated: comandaDialog.open() }
    Shortcut { sequence: "F4"; onActivated: cashDialog.open() }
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
    Shortcut { sequence: "Ctrl+1"; onActivated: window.go(0) }
    Shortcut { sequence: "Ctrl+2"; onActivated: window.go(1) }
    Shortcut { sequence: "Ctrl+3"; onActivated: window.go(2) }
    Shortcut { sequence: "Ctrl+4"; onActivated: window.go(3) }
    Shortcut { sequence: "Ctrl+5"; onActivated: window.go(4) }
    Shortcut { sequence: "Ctrl+6"; onActivated: window.go(5) }
    Shortcut { sequence: "Ctrl+7"; onActivated: window.go(6) }
    Shortcut { sequence: "Ctrl+8"; onActivated: window.go(7) }

    // Tras desbloquear con la clave maestra (Ctrl+P) se abre el menú oculto
    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "openHiddenMenu")
                settingsPage.openHiddenMenu()
        }
    }
}
