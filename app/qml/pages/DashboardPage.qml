import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Inicio: bienvenida, fecha, resumen de ventas del día, gráfica de la
 * semana, actividad reciente, pedidos en curso, inventario bajo y accesos
 * rápidos. Rejilla adaptable: 4 → 2 columnas de KPIs y 2 → 1 columna de
 * paneles según el ancho disponible.
 */
ScrollPage {
    id: page

    readonly property var d: Business.dashboard
    readonly property bool wide: contentWidth >= 1040
    readonly property int kpiCols: contentWidth >= 960 ? 4 : 2

    Component.onCompleted: Business.refresh_dashboard()

    function greeting() {
        var h = new Date().getHours()
        return h < 12 ? "Buenos días" : h < 19 ? "Buenas tardes" : "Buenas noches"
    }

    // ---------- bienvenida ----------
    SectionHeader {
        Layout.fillWidth: true
        title: page.greeting() + (window.userName ? ", " + window.userName : "")
        subtitle: {
            var s = page.d.dateLabel || ""
            return s.length > 0 ? s.charAt(0).toUpperCase() + s.slice(1) + " · " + Bridge.businessName : Bridge.businessName
        }
        SecondaryButton {
            iconName: "clipboard-list"
            text: "Nueva comanda"
            onClicked: window.newComanda()
        }
        PrimaryButton {
            iconName: "shopping-cart"
            text: "Ir al punto de venta"
            onClicked: window.navigate("pos")
        }
    }

    // ---------- KPIs del día ----------
    GridLayout {
        Layout.fillWidth: true
        columns: page.kpiCols
        columnSpacing: Theme.cardGap
        rowSpacing: Theme.cardGap

        StatCard {
            Layout.fillWidth: true
            title: "Ventas de hoy"
            value: Bridge.money(page.d.todaySales || 0)
            iconName: "banknote"
            kind: "accent"
            detail: {
                var y = page.d.yesterdaySales || 0
                var p = page.d.deltaPct || 0
                if (y <= 0 && (page.d.todaySales || 0) <= 0) return "Sin ventas registradas aún"
                if (y <= 0) return "Ayer no hubo ventas"
                return (p >= 0 ? "▲ " : "▼ ") + Math.abs(p).toLocaleString(Qt.locale(), "f", 1) + " % vs. ayer"
            }
            interactive: true
            onClicked: window.navigate("reportes")
        }
        StatCard {
            Layout.fillWidth: true
            title: "Tickets"
            value: String(page.d.todayTickets || 0)
            iconName: "receipt"
            kind: "success"
            detail: (page.d.todayItems || 0) + " artículos vendidos"
        }
        StatCard {
            Layout.fillWidth: true
            title: "Ticket promedio"
            value: Bridge.money(page.d.todayAvg || 0)
            iconName: "trending-up"
            kind: "accent"
            detail: "Promedio por venta de hoy"
        }
        StatCard {
            Layout.fillWidth: true
            title: "Pedidos en curso"
            value: String(Comandas.pendingCount + Comandas.preparingCount + Comandas.readyCount)
            iconName: "clipboard-list"
            kind: Comandas.readyCount > 0 ? "warning" : "accent"
            detail: Comandas.readyCount > 0 ? Comandas.readyCount + " listos para entregar"
                                            : Comandas.pendingCount + " pendientes · " + Comandas.preparingCount + " en cocina"
            interactive: true
            onClicked: window.navigate("pedidos")
        }
    }

    // ---------- gráfica + accesos rápidos ----------
    GridLayout {
        Layout.fillWidth: true
        columns: page.wide ? 3 : 1
        columnSpacing: Theme.cardGap
        rowSpacing: Theme.cardGap

        Card {
            Layout.fillWidth: true
            Layout.columnSpan: page.wide ? 2 : 1
            Layout.preferredWidth: 2
            Layout.preferredHeight: 320
            title: "Ventas de los últimos 7 días"
            subtitle: "Total de la semana: " + Bridge.money(page.d.weekTotal || 0)
            actions: AppButton {
                variant: "ghost"
                size: "small"
                text: "Ver estadísticas"
                iconName: "arrow-right"
                onClicked: window.navigate("estadisticas")
            }
            BarChart {
                anchors.fill: parent
                model: page.d.week || []
                highlightIndex: (page.d.week || []).length - 1
            }
        }

        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 320
            title: "Accesos rápidos"
            GridLayout {
                anchors.fill: parent
                columns: 2
                columnSpacing: 10
                rowSpacing: 10
                Repeater {
                    model: [
                        { key: "pos", icon: "shopping-cart", label: "Vender" },
                        { key: "pedidos", icon: "clipboard-list", label: "Pedidos" },
                        { key: "mesas", icon: "armchair", label: "Mesas" },
                        { key: "productos", icon: "utensils", label: "Productos" },
                        { key: "inventario", icon: "boxes", label: "Inventario" },
                        { key: "gastos", icon: "wallet", label: "Registrar gasto" }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: Theme.buttonRadius
                        color: qa.containsMouse ? T.selected : T.subtle
                        border.width: 1
                        border.color: qa.containsMouse ? "#BFDBFE" : T.border
                        Behavior on color { ColorAnimation { duration: Theme.animFast } }
                        Column {
                            anchors.centerIn: parent
                            spacing: 6
                            width: parent.width - 12
                            Icon {
                                anchors.horizontalCenter: parent.horizontalCenter
                                name: modelData.icon
                                size: Theme.iconAction
                                color: T.accent
                            }
                            Text {
                                width: parent.width
                                horizontalAlignment: Text.AlignHCenter
                                text: modelData.label
                                font.pixelSize: Theme.fontSmall
                                font.weight: Font.Medium
                                color: T.text
                                elide: Text.ElideRight
                            }
                        }
                        MouseArea {
                            id: qa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: window.navigate(modelData.key)
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.label
                    }
                }
            }
        }
    }

    // ---------- actividad, pedidos e inventario ----------
    GridLayout {
        Layout.fillWidth: true
        columns: page.contentWidth >= 1180 ? 3 : page.contentWidth >= 760 ? 2 : 1
        columnSpacing: Theme.cardGap
        rowSpacing: Theme.cardGap

        // actividad reciente
        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 380
            title: "Actividad reciente"
            subtitle: "Últimas ventas cobradas"
            ColumnLayout {
                anchors.fill: parent
                spacing: 0
                Repeater {
                    model: Business.recentSales
                    delegate: Rectangle {
                        required property int index
                        required property var model
                        visible: index < 6
                        Layout.fillWidth: true
                        Layout.preferredHeight: visible ? 48 : 0
                        color: "transparent"
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: T.hover; visible: index < 5 }
                        RowLayout {
                            anchors.fill: parent
                            spacing: 12
                            Rectangle {
                                Layout.preferredWidth: 32; Layout.preferredHeight: 32
                                radius: 8
                                color: T.successBg
                                Icon { anchors.centerIn: parent; name: "receipt"; size: Theme.iconButton; color: T.success }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1
                                Text {
                                    Layout.fillWidth: true
                                    text: "Venta #" + model.folio + (model.customer ? " · " + model.customer : "")
                                    font.pixelSize: Theme.fontBody
                                    font.weight: Font.Medium
                                    color: T.text
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: model.time + " · " + model.typeLabel + " · " + model.methodLabel
                                    font.pixelSize: Theme.fontCaption
                                    color: T.textSec
                                    elide: Text.ElideRight
                                }
                            }
                            Text {
                                text: Bridge.money(model.total)
                                font.pixelSize: Theme.fontBody
                                font.weight: Font.DemiBold
                                color: T.text
                            }
                        }
                    }
                }
                Item { Layout.fillHeight: true; visible: Business.recentSales.count > 0 }
                EmptyState {
                    visible: Business.recentSales.count === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    iconName: "receipt"
                    title: "Sin ventas todavía"
                    detail: "Las ventas cobradas aparecerán aquí."
                }
            }
        }

        // pedidos en curso
        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 380
            title: "Pedidos pendientes"
            subtitle: "Comandas abiertas en cocina"
            actions: AppButton {
                variant: "ghost"; size: "small"; text: "Ver todos"; iconName: "arrow-right"
                onClicked: window.navigate("pedidos")
            }
            ColumnLayout {
                anchors.fill: parent
                spacing: 0
                Repeater {
                    model: Comandas.open_comandas
                    delegate: Rectangle {
                        required property int index
                        required property var model
                        visible: index < 6
                        Layout.fillWidth: true
                        Layout.preferredHeight: visible ? 48 : 0
                        color: "transparent"
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: T.hover; visible: index < 5 }
                        RowLayout {
                            anchors.fill: parent
                            spacing: 12
                            Rectangle {
                                Layout.preferredWidth: 32; Layout.preferredHeight: 32
                                radius: 8
                                color: model.status === "lista" ? T.successBg : model.status === "en_preparacion" ? T.infoBg : T.warningBg
                                Icon {
                                    anchors.centerIn: parent
                                    name: model.status === "lista" ? "bell-ring" : model.status === "en_preparacion" ? "chef-hat" : "clock"
                                    size: Theme.iconButton
                                    color: model.status === "lista" ? T.success : model.status === "en_preparacion" ? T.accent : T.warningText
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1
                                Text {
                                    Layout.fillWidth: true
                                    text: "#" + model.folio + " · " + (model.table_name || "Sin mesa")
                                    font.pixelSize: Theme.fontBody
                                    font.weight: Font.Medium
                                    color: T.text
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: (model.waiter || "PC") + " · " + String(model.created_at).substring(11, 16)
                                    font.pixelSize: Theme.fontCaption
                                    color: T.textSec
                                    elide: Text.ElideRight
                                }
                            }
                            StatusBadge {
                                text: model.status_label
                                kind: model.status === "lista" ? "success" : model.status === "en_preparacion" ? "info" : "warning"
                            }
                        }
                    }
                }
                Item { Layout.fillHeight: true; visible: Comandas.open_comandas.count > 0 }
                EmptyState {
                    visible: Comandas.open_comandas.count === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    iconName: "circle-check"
                    title: "Todo al día"
                    detail: "No hay comandas pendientes."
                }
            }
        }

        // inventario bajo
        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 380
            Layout.columnSpan: page.contentWidth >= 1180 || page.contentWidth < 760 ? 1 : 2
            title: "Inventario bajo"
            subtitle: (page.d.lowStock || []).length > 0 ? (page.d.lowStock || []).length + " insumos en o bajo el mínimo" : "Existencias en orden"
            actions: AppButton {
                variant: "ghost"; size: "small"; text: "Inventario"; iconName: "arrow-right"
                onClicked: window.navigate("inventario")
            }
            ColumnLayout {
                anchors.fill: parent
                spacing: 0
                Repeater {
                    id: lowRep
                    model: page.d.lowStock || []
                    delegate: Rectangle {
                        required property int index
                        required property var modelData
                        readonly property var model: modelData
                        visible: index < 6
                        Layout.fillWidth: true
                        Layout.preferredHeight: visible ? 48 : 0
                        color: "transparent"
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: T.hover; visible: index < 5 }
                        RowLayout {
                            anchors.fill: parent
                            spacing: 12
                            Rectangle {
                                Layout.preferredWidth: 32; Layout.preferredHeight: 32
                                radius: 8
                                color: Number(model.stock) <= 0 ? T.dangerBg : T.warningBg
                                Icon {
                                    anchors.centerIn: parent
                                    name: Number(model.stock) <= 0 ? "package-x" : "triangle-alert"
                                    size: Theme.iconButton
                                    color: Number(model.stock) <= 0 ? T.danger : T.warningText
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1
                                Text {
                                    Layout.fillWidth: true
                                    text: model.name
                                    font.pixelSize: Theme.fontBody
                                    font.weight: Font.Medium
                                    color: T.text
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: "Mínimo " + Number(model.min_stock).toLocaleString(Qt.locale(), "f", 1).replace(/\.0$/, "") + " " + model.unit
                                    font.pixelSize: Theme.fontCaption
                                    color: T.textSec
                                    elide: Text.ElideRight
                                }
                            }
                            StatusBadge {
                                text: Number(model.stock).toLocaleString(Qt.locale(), "f", 1).replace(/\.0$/, "") + " " + model.unit
                                kind: Number(model.stock) <= 0 ? "danger" : "warning"
                            }
                        }
                    }
                }
                Item { Layout.fillHeight: true; visible: lowRep.count > 0 }
                EmptyState {
                    visible: lowRep.count === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    iconName: "package-check"
                    title: "Sin faltantes"
                    detail: "Ningún insumo está por debajo de su mínimo."
                }
            }
        }
    }

    // ---------- resumen del mes ----------
    GridLayout {
        Layout.fillWidth: true
        columns: page.kpiCols >= 4 ? 3 : 1
        columnSpacing: Theme.cardGap
        rowSpacing: Theme.cardGap
        StatCard {
            Layout.fillWidth: true
            title: "Ventas del mes"
            value: Bridge.money(page.d.monthSales || 0)
            iconName: "calendar"
            kind: "accent"
            detail: "Desde el día 1"
        }
        StatCard {
            Layout.fillWidth: true
            title: "Gastos del mes"
            value: Bridge.money(page.d.monthExpenses || 0)
            iconName: "wallet"
            kind: "warning"
            detail: "Renta, servicios, nómina…"
            interactive: true
            onClicked: window.navigate("gastos")
        }
        StatCard {
            Layout.fillWidth: true
            title: "Resultado del mes"
            value: Bridge.money(page.d.monthNet || 0)
            iconName: (page.d.monthNet || 0) >= 0 ? "trending-up" : "trending-down"
            kind: (page.d.monthNet || 0) >= 0 ? "success" : "danger"
            detail: "Ventas − gastos registrados"
            interactive: true
            onClicked: window.navigate("reportes")
        }
    }
}
