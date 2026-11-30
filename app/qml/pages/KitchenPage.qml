import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Pedidos (cocina): comandas de los meseros (APK Android) y manuales.
 * Flujo: pendiente → en preparación → lista → entregada.
 *  - Pantallas anchas: tablero de 3 columnas (Pendientes · En preparación · Listas).
 *  - Pantallas angostas: pestañas por estado con una sola columna.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property int innerTab: 0            // compatibilidad (navegación antigua)
    property int statusTab: 0           // vista angosta: 0 pendiente · 1 preparación · 2 lista
    readonly property bool board: width >= 960

    readonly property var statuses: [
        { key: "pendiente", title: "Pendientes", icon: "clock", kind: "warning",
          next: "en_preparacion", nextText: "Preparar", nextIcon: "chef-hat" },
        { key: "en_preparacion", title: "En preparación", icon: "flame", kind: "accent",
          next: "lista", nextText: "Marcar lista", nextIcon: "bell-ring" },
        { key: "lista", title: "Listas para entregar", icon: "circle-check", kind: "success",
          next: "entregada", nextText: "Entregada", nextIcon: "check-check" }
    ]

    function rowsFor(status) {
        var all = Comandas.open_comandas.rows, out = []
        for (var i = 0; i < all.length; i++)
            if (all[i].status === status) out.push(all[i])
        return out
    }
    function countFor(status) {
        return status === "pendiente" ? Comandas.pendingCount
             : status === "en_preparacion" ? Comandas.preparingCount : Comandas.readyCount
    }
    function toneOf(kind) { return kind === "success" ? T.success : kind === "warning" ? T.warning : T.accent }
    function toneBgOf(kind) { return kind === "success" ? T.successBg : kind === "warning" ? T.warningBg : T.infoBg }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.cardGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Pedidos"
            subtitle: Comandas.pendingCount + " pendientes · " +
                      Comandas.preparingCount + " en preparación · " +
                      Comandas.readyCount + " listas"
            AppButton {
                variant: "secondary"
                iconName: "refresh-cw"
                text: "Actualizar"
                onClicked: Comandas.refresh()
            }
            AppButton {
                iconName: "plus"
                text: "Comanda manual"
                onClicked: manualDialog.open()
            }
        }

        // filtros
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            FilterDropdown {
                id: tableFilter
                objectName: "kitchenTableFilter"
                Layout.preferredWidth: 220
                model: ["Todas las mesas"].concat(
                    Comandas.tables.rows.map(function (t) { return t.name }))
                onActivated: function (idx) {
                    Comandas.set_table_filter(idx === 0 ? "" : Comandas.tables.rows[idx - 1].name)
                }
            }
            TabBar {
                visible: !page.board
                Layout.fillWidth: true
                currentIndex: page.statusTab
                onActivated: function (i) { page.statusTab = i }
                tabs: page.statuses.map(function (s) {
                    return { text: s.title, icon: s.icon, count: page.countFor(s.key) } })
            }
            Item { Layout.fillWidth: true; visible: page.board }
        }

        // tablero
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Theme.cardGap

            Repeater {
                model: page.statuses
                delegate: Rectangle {
                    id: column
                    readonly property var spec: modelData
                    readonly property var rows: page.rowsFor(spec.key)
                    visible: page.board || page.statusTab === index
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1
                    radius: Theme.cardRadius
                    color: T.subtle
                    border.width: 1
                    border.color: T.border

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 12

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.leftMargin: 4
                            spacing: 8
                            Rectangle {
                                width: 28; height: 28; radius: 8
                                color: page.toneBgOf(column.spec.kind)
                                Icon { anchors.centerIn: parent; name: column.spec.icon; size: 16
                                       color: page.toneOf(column.spec.kind) }
                            }
                            Text {
                                Layout.fillWidth: true
                                text: column.spec.title
                                font.pixelSize: Theme.fontNormal
                                font.weight: Font.DemiBold
                                color: T.text
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                height: 22; radius: 11
                                width: Math.max(22, cnt.implicitWidth + 12)
                                color: T.surface
                                border.width: 1
                                border.color: T.border
                                Text { id: cnt; anchors.centerIn: parent; text: String(column.rows.length)
                                       font.pixelSize: Theme.fontSmall; font.weight: Font.DemiBold; color: T.textSec }
                            }
                        }

                        ListView {
                            id: list
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            spacing: 10
                            model: column.rows
                            boundsBehavior: Flickable.StopAtBounds
                            C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }

                            delegate: Rectangle {
                                id: orderCard
                                readonly property var c: modelData
                                width: list.width
                                height: body.implicitHeight + 32
                                radius: Theme.cardRadius - 2
                                color: T.surface
                                border.width: 1
                                border.color: cardMouse.containsMouse ? T.borderStrong : T.border

                                Rectangle {
                                    anchors { left: parent.left; top: parent.top; bottom: parent.bottom
                                              topMargin: 10; bottomMargin: 10 }
                                    width: 3; radius: 2
                                    color: page.toneOf(column.spec.kind)
                                }
                                MouseArea { id: cardMouse; anchors.fill: parent; hoverEnabled: true
                                            acceptedButtons: Qt.NoButton }

                                ColumnLayout {
                                    id: body
                                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
                                    spacing: 8

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 8
                                        Text {
                                            text: "#" + orderCard.c.folio
                                            font.pixelSize: Theme.fontNormal
                                            font.weight: Font.Bold
                                            color: page.toneOf(column.spec.kind)
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: orderCard.c.table_name || "Sin mesa"
                                            font.pixelSize: Theme.fontNormal
                                            font.weight: Font.DemiBold
                                            color: T.text
                                            elide: Text.ElideRight
                                        }
                                        Icon { name: "clock"; size: 13; color: T.textMuted }
                                        Text {
                                            text: String(orderCard.c.created_at || "").substring(11, 16)
                                            font.pixelSize: Theme.fontSmall
                                            color: T.textSec
                                        }
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        Icon { name: "user"; size: 13; color: T.textMuted }
                                        Text {
                                            Layout.fillWidth: true
                                            text: (orderCard.c.waiter || "Sin mesero") +
                                                  ((orderCard.c.customer_name || "").length > 0
                                                   ? " · " + orderCard.c.customer_name : "")
                                            font.pixelSize: Theme.fontSmall
                                            color: T.textSec
                                            elide: Text.ElideRight
                                        }
                                    }
                                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: T.border }
                                    Text {
                                        Layout.fillWidth: true
                                        text: orderCard.c.items_text || ""
                                        font.pixelSize: Theme.fontBody
                                        color: T.text
                                        wrapMode: Text.WordWrap
                                        lineHeight: 1.15
                                    }
                                    Rectangle {
                                        visible: (orderCard.c.note || "").length > 0
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: noteRow.implicitHeight + 12
                                        radius: 6
                                        color: T.warningBg
                                        RowLayout {
                                            id: noteRow
                                            anchors { left: parent.left; right: parent.right
                                                      verticalCenter: parent.verticalCenter; margins: 8 }
                                            spacing: 6
                                            Icon { name: "sticky-note"; size: 13; color: T.warningText
                                                   Layout.alignment: Qt.AlignTop }
                                            Text {
                                                Layout.fillWidth: true
                                                text: orderCard.c.note || ""
                                                font.pixelSize: Theme.fontSmall
                                                color: T.warningText
                                                wrapMode: Text.WordWrap
                                            }
                                        }
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Layout.topMargin: 2
                                        spacing: 8
                                        AppButton {
                                            Layout.fillWidth: true
                                            size: "small"
                                            iconName: column.spec.nextIcon
                                            text: column.spec.nextText
                                            onClicked: Comandas.set_status(orderCard.c.id, column.spec.next)
                                        }
                                        IconButton {
                                            variant: "danger"
                                            iconName: "x"
                                            tip: "Cancelar comanda"
                                            onClicked: Comandas.set_status(orderCard.c.id, "cancelada")
                                        }
                                    }
                                }
                            }

                            EmptyState {
                                anchors.fill: parent
                                visible: list.count === 0
                                iconName: column.spec.icon
                                title: "Sin comandas"
                                detail: index === 0 ? "Las comandas nuevas de los meseros aparecen aquí."
                                      : index === 1 ? "Pulsa «Preparar» en una comanda pendiente."
                                                    : "Aquí verás los platillos listos para servir."
                            }
                        }
                    }
                }
            }
        }
    }

    ManualComandaDialog { id: manualDialog }
}
