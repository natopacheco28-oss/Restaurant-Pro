import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Mesas: plano de mesas con ocupación EN VIVO según las comandas abiertas
 * (libre · ocupada · lista para entregar). Alta, edición y baja de mesas
 * (compartidas con la APK de meseros) y acceso directo a sus pedidos.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property string filter: "todas"
    readonly property var board: Comandas.tableBoard
    readonly property var shown: board.filter(function (t) {
        if (filter === "todas") return true
        return t.status === filter
    }).filter(function (t) {
        var q = search.text.trim().toLowerCase()
        return q.length === 0 || String(t.name).toLowerCase().indexOf(q) >= 0
                || String(t.waiters).toLowerCase().indexOf(q) >= 0
    })
    function countOf(st) {
        var n = 0
        for (var i = 0; i < board.length; i++) if (board[i].status === st) n++
        return n
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.sectionGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Mesas"
            subtitle: page.board.length + " mesas · ocupación en tiempo real"
            SecondaryButton {
                iconName: "refresh-cw"
                text: "Actualizar"
                onClicked: Comandas.refresh()
            }
            PrimaryButton {
                iconName: "plus"
                text: "Nueva mesa"
                onClicked: window.requireUnlock("nuevaMesa")
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth >= 900 ? 4 : 2
            columnSpacing: Theme.cardGap
            rowSpacing: Theme.cardGap
            StatCard {
                Layout.fillWidth: true
                title: "Libres"; value: String(page.countOf("libre"))
                iconName: "armchair"; kind: "success"
                detail: "Disponibles para sentar"
                interactive: true; onClicked: page.filter = "libre"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Ocupadas"; value: String(page.countOf("ocupada"))
                iconName: "users"; kind: "accent"
                detail: "Con pedidos en cocina"
                interactive: true; onClicked: page.filter = "ocupada"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Listas para entregar"; value: String(page.countOf("lista"))
                iconName: "bell-ring"; kind: page.countOf("lista") > 0 ? "warning" : "accent"
                detail: "Platillos esperando mesero"
                interactive: true; onClicked: page.filter = "lista"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Capacidad"
                value: {
                    var s = 0
                    for (var i = 0; i < page.board.length; i++) s += page.board[i].seats
                    return String(s)
                }
                iconName: "layout-grid"; kind: "accent"
                detail: "Lugares en total"
            }
        }

        Card {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ColumnLayout {
                anchors.fill: parent
                spacing: Theme.cardGap

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    SearchField {
                        id: search
                        Layout.preferredWidth: 260
                        placeholderOverride: "Buscar mesa o mesero…"
                    }
                    Item { Layout.fillWidth: true }
                    Repeater {
                        model: [
                            { key: "todas", label: "Todas" },
                            { key: "libre", label: "Libres" },
                            { key: "ocupada", label: "Ocupadas" },
                            { key: "lista", label: "Listas" }
                        ]
                        delegate: AppButton {
                            required property var modelData
                            size: "small"
                            variant: page.filter === modelData.key ? "primary" : "secondary"
                            text: modelData.label
                            onClicked: page.filter = modelData.key
                        }
                    }
                }

                C.ScrollView {
                    id: scroller
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    contentWidth: availableWidth
                    visible: page.shown.length > 0

                    Flow {
                        id: flow
                        width: scroller.availableWidth
                        spacing: Theme.cardGap
                        readonly property int cols: Math.max(1, Math.floor((width + spacing) / (248 + spacing)))
                        readonly property real cardW: (width - spacing * (cols - 1)) / cols

                        Repeater {
                            model: page.shown
                            delegate: Rectangle {
                                id: tcard
                                required property var modelData
                                readonly property var t: modelData
                                readonly property color tone: t.status === "lista" ? T.warning
                                                            : t.status === "ocupada" ? T.accent : T.success
                                width: flow.cardW
                                height: 150
                                radius: Theme.cardRadius
                                color: T.surface
                                border.width: 1
                                border.color: hov.hovered ? T.borderStrong : T.border
                                Behavior on border.color { ColorAnimation { duration: Theme.animFast } }

                                Rectangle {
                                    width: 3; radius: 2
                                    anchors.left: parent.left; anchors.leftMargin: 0
                                    anchors.top: parent.top; anchors.bottom: parent.bottom
                                    anchors.topMargin: 14; anchors.bottomMargin: 14
                                    color: tcard.tone
                                }

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 16
                                    spacing: 6
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 8
                                        Text {
                                            Layout.fillWidth: true
                                            text: tcard.t.name
                                            font.pixelSize: Theme.fontSubtitle
                                            font.weight: Font.DemiBold
                                            color: T.text
                                            elide: Text.ElideRight
                                        }
                                        StatusBadge {
                                            text: tcard.t.status === "lista" ? "Lista" : tcard.t.status === "ocupada" ? "Ocupada" : "Libre"
                                            kind: tcard.t.status === "lista" ? "warning" : tcard.t.status === "ocupada" ? "info" : "success"
                                        }
                                    }
                                    RowLayout {
                                        spacing: 6
                                        Icon { name: "users"; size: 14; color: T.textMuted }
                                        Text {
                                            text: tcard.t.seats > 0 ? tcard.t.seats + " lugares" : "Mesa no registrada"
                                            font.pixelSize: Theme.fontSmall
                                            color: T.textSec
                                        }
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: tcard.t.comandas > 0
                                              ? tcard.t.comandas + (tcard.t.comandas === 1 ? " comanda" : " comandas") + " · "
                                                + tcard.t.items + " art. · desde " + tcard.t.since
                                              : "Sin pedidos abiertos"
                                        font.pixelSize: Theme.fontSmall
                                        color: tcard.t.comandas > 0 ? T.text : T.textMuted
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        visible: tcard.t.waiters.length > 0
                                        text: "Atiende: " + tcard.t.waiters
                                        font.pixelSize: Theme.fontSmall
                                        color: T.textSec
                                        elide: Text.ElideRight
                                    }
                                    Item { Layout.fillHeight: true }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        AppButton {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: implicitWidth
                                            size: "small"
                                            variant: tcard.t.comandas > 0 ? "secondary" : "outline"
                                            iconName: tcard.t.comandas > 0 ? "clipboard-list" : "plus"
                                            text: tcard.t.comandas > 0 ? "Ver pedidos" : "Comanda"
                                            onClicked: {
                                                if (tcard.t.comandas > 0) {
                                                    Comandas.set_table_filter(tcard.t.name)
                                                    window.navigate("pedidos")
                                                } else {
                                                    manualDialog.openForTable(tcard.t.name)
                                                }
                                            }
                                        }
                                        IconButton {
                                            visible: tcard.t.id > 0
                                            iconName: "pencil"
                                            tip: "Editar mesa"
                                            onClicked: window.requireUnlock("editarMesa:" + tcard.t.id)
                                        }
                                        IconButton {
                                            visible: tcard.t.id > 0
                                            iconName: "trash-2"
                                            tip: "Eliminar mesa"
                                            variant: "danger"
                                            onClicked: deleteDialog.openFor(tcard.t)
                                        }
                                    }
                                }
                                HoverHandler { id: hov }
                            }
                        }
                    }
                }

                EmptyState {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: page.shown.length === 0
                    iconName: "armchair"
                    title: page.board.length === 0 ? "Aún no hay mesas" : "Sin resultados"
                    detail: page.board.length === 0
                            ? "Registra las mesas del restaurante; los meseros las verán en la APK."
                            : "Ninguna mesa coincide con el filtro."
                    actionText: page.board.length === 0 ? "Nueva mesa" : "Ver todas"
                    onActionClicked: page.board.length === 0 ? window.requireUnlock("nuevaMesa")
                                                              : (page.filter = "todas", search.text = "")
                }
            }
        }
    }

    // ---------- alta / edición ----------
    DialogWindow {
        id: tableDialog
        title: editId > 0 ? "Editar mesa" : "Nueva mesa"
        preferredWidth: 480
        property int editId: 0
        function openFor(t) {
            editId = t ? t.id : 0
            nameField.text = t ? t.name : ""
            seatsField.value = t ? Math.max(1, t.seats) : 4
            errorText.text = ""
            open()
            nameField.forceActiveFocus()
        }
        function save() {
            var r = editId > 0 ? Comandas.update_table(editId, nameField.text, seatsField.value)
                               : Comandas.add_table(nameField.text, seatsField.value)
            if (!r.ok) { errorText.text = r.message; return }
            Bridge.notify(r.message || "Guardado", nameField.text, "success")
            close()
        }

        ColumnLayout {
            width: parent.width
            spacing: Theme.formRowGap
            FormField {
                label: "Nombre de la mesa"
                required: true
                Field {
                    id: nameField
                    placeholderOverride: "Ej. Mesa 1, Terraza 2, Barra…"
                    onAccepted: tableDialog.save()
                }
            }
            FormField {
                label: "Lugares"
                helper: "Número de comensales que caben en la mesa"
                SpinBox {
                    id: seatsField
                    from: 1; to: 40; value: 4
                    editable: true
                    implicitHeight: Theme.fieldHeight
                    font.pixelSize: Theme.fontBody
                }
            }
            Text {
                id: errorText
                Layout.fillWidth: true
                visible: text.length > 0
                color: T.danger
                font.pixelSize: Theme.fontSmall
                wrapMode: Text.WordWrap
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 8
                spacing: 8
                Item { Layout.fillWidth: true }
                SecondaryButton { text: "Cancelar"; onClicked: tableDialog.close() }
                PrimaryButton {
                    text: tableDialog.editId > 0 ? "Guardar cambios" : "Crear mesa"
                    iconName: "check"
                    enabled: nameField.text.trim().length > 0
                    onClicked: tableDialog.save()
                }
            }
        }
    }

    ConfirmDialog {
        id: deleteDialog
        property int targetId: 0
        heading: "Eliminar mesa"
        destructive: true
        confirmText: "Eliminar"
        function openFor(t) {
            targetId = t.id
            message = "¿Eliminar «" + t.name + "»?" + (t.comandas > 0
                ? " Tiene " + t.comandas + " comanda(s) abierta(s); las comandas se conservan." : "")
            open()
        }
        onConfirmed: {
            var r = Comandas.remove_table(targetId)
            Bridge.notify(r.ok ? "Mesa eliminada" : "Error", r.message || "", r.ok ? "success" : "error")
        }
    }

    ManualComandaDialog { id: manualDialog }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "nuevaMesa") tableDialog.openFor(null)
            else if (String(action).indexOf("editarMesa:") === 0) {
                var id = Number(String(action).split(":")[1])
                for (var i = 0; i < page.board.length; i++)
                    if (page.board[i].id === id) { tableDialog.openFor(page.board[i]); break }
            }
        }
    }
}
