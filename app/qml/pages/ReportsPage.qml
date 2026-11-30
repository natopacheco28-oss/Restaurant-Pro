import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import QtQuick.Dialogs
import Theme
import "../components"

/*
 * Reportes: estado de resultados simplificado del periodo (ventas −
 * gastos − merma), desglose por método de pago, tipo de pedido, productos
 * más vendidos y gastos por categoría. Exporta cada reporte a Excel/CSV.
 */
ScrollPage {
    id: page

    property string preset: "mes"
    property string dateFrom: ""
    property string dateTo: ""
    property var r: ({})
    readonly property int cols: contentWidth >= 1000 ? 2 : 1

    function iso(d) {
        function p(n) { return n < 10 ? "0" + n : "" + n }
        return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate())
    }
    function applyPreset(p) {
        preset = p
        var t = new Date()
        var from = new Date(t)
        if (p === "semana") from.setDate(t.getDate() - ((t.getDay() + 6) % 7))
        else if (p === "mes") from = new Date(t.getFullYear(), t.getMonth(), 1)
        else if (p === "mesant") {
            from = new Date(t.getFullYear(), t.getMonth() - 1, 1)
            t = new Date(t.getFullYear(), t.getMonth(), 0)
        } else if (p === "anio") from = new Date(t.getFullYear(), 0, 1)
        dateFrom = iso(from)
        dateTo = iso(t)
        fromF.text = dateFrom
        toF.text = dateTo
        load()
    }
    function load() {
        var res = Business.report(dateFrom, dateTo)
        if (!res.ok) { Bridge.notify("Reportes", res.message || "", "error"); return }
        r = res
    }
    function exportAs(kind) { exportDialog.kind = kind; exportDialog.open() }

    Component.onCompleted: applyPreset("mes")
    Connections {
        target: Business
        function onDashboardChanged() { if (page.dateFrom) page.load() }
    }

    SectionHeader {
        Layout.fillWidth: true
        title: "Reportes"
        subtitle: "Resultados del " + page.dateFrom + " al " + page.dateTo
        SecondaryButton { iconName: "file-spreadsheet"; text: "Ventas"; onClicked: page.exportAs("ventas") }
        SecondaryButton { iconName: "file-spreadsheet"; text: "Gastos"; onClicked: page.exportAs("gastos") }
        PrimaryButton { iconName: "download"; text: "Exportar resumen"; onClicked: page.exportAs("resumen") }
    }

    // ---------- periodo ----------
    Card {
        Layout.fillWidth: true
        compact: true
        Flow {
            anchors.left: parent.left
            anchors.right: parent.right
            spacing: 8
            Repeater {
                model: [{ k: "hoy", l: "Hoy" }, { k: "semana", l: "Esta semana" }, { k: "mes", l: "Este mes" },
                        { k: "mesant", l: "Mes anterior" }, { k: "anio", l: "Este año" }]
                delegate: AppButton {
                    required property var modelData
                    size: "small"
                    height: Theme.searchHeight
                    variant: page.preset === modelData.k ? "primary" : "secondary"
                    text: modelData.l
                    onClicked: page.applyPreset(modelData.k)
                }
            }
            Rectangle { width: 1; height: Theme.searchHeight; color: T.border }
            Field { id: fromF; width: 140; height: Theme.searchHeight; iconName: "calendar"; inputMask: "9999-99-99" }
            Text { text: "a"; height: Theme.searchHeight; verticalAlignment: Text.AlignVCenter; color: T.textSec; font.pixelSize: Theme.fontBody }
            Field { id: toF; width: 140; height: Theme.searchHeight; iconName: "calendar"; inputMask: "9999-99-99" }
            AppButton {
                size: "small"
                height: Theme.searchHeight
                variant: "outline"
                iconName: "refresh-cw"
                text: "Aplicar"
                onClicked: { page.preset = "custom"; page.dateFrom = fromF.text; page.dateTo = toF.text; page.load() }
            }
        }
    }

    // ---------- KPIs ----------
    GridLayout {
        Layout.fillWidth: true
        columns: page.contentWidth >= 960 ? 4 : 2
        columnSpacing: Theme.cardGap
        rowSpacing: Theme.cardGap
        StatCard {
            Layout.fillWidth: true
            title: "Ventas"; value: Bridge.money(page.r.sales || 0)
            iconName: "banknote"; kind: "accent"
            detail: (page.r.tickets || 0) + " tickets · promedio " + Bridge.money(page.r.avg || 0)
        }
        StatCard {
            Layout.fillWidth: true
            title: "Gastos"; value: Bridge.money(page.r.expenses || 0)
            iconName: "wallet"; kind: "warning"
            detail: (page.r.expenseCount || 0) + " registros"
            interactive: true; onClicked: window.navigate("gastos")
        }
        StatCard {
            Layout.fillWidth: true
            title: "Merma"; value: Bridge.money(page.r.merma || 0)
            iconName: "trash-2"; kind: (page.r.merma || 0) > 0 ? "danger" : "success"
            detail: "Pérdida de inventario"
        }
        StatCard {
            Layout.fillWidth: true
            title: "Resultado"; value: Bridge.money(page.r.net || 0)
            iconName: (page.r.net || 0) >= 0 ? "trending-up" : "trending-down"
            kind: (page.r.net || 0) >= 0 ? "success" : "danger"
            detail: "Ventas − gastos − merma"
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: page.cols
        columnSpacing: Theme.cardGap
        rowSpacing: Theme.cardGap

        // estado de resultados
        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            title: "Estado de resultados"
            subtitle: "Resumen del periodo"
            ColumnLayout {
                anchors.left: parent.left
                anchors.right: parent.right
                spacing: 0
                Repeater {
                    model: [
                        { l: "Ventas brutas", v: (page.r.sales || 0) + (page.r.discounts || 0), s: 1 },
                        { l: "Descuentos", v: -(page.r.discounts || 0), s: 0 },
                        { l: "Ventas netas", v: page.r.sales || 0, s: 2 },
                        { l: "Impuestos incluidos", v: page.r.taxes || 0, s: 0 },
                        { l: "Propinas", v: page.r.tips || 0, s: 0 },
                        { l: "Gastos operativos", v: -(page.r.expenses || 0), s: 0 },
                        { l: "Merma de inventario", v: -(page.r.merma || 0), s: 0 },
                        { l: "Resultado del periodo", v: page.r.net || 0, s: 3 }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        Layout.preferredHeight: modelData.s >= 2 ? 48 : 40
                        color: modelData.s === 3 ? T.subtle : "transparent"
                        radius: modelData.s === 3 ? Theme.buttonRadius : 0
                        Rectangle { visible: modelData.s === 2; anchors.top: parent.top; width: parent.width; height: 1; color: T.border }
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: modelData.s === 3 ? 12 : 0
                            anchors.rightMargin: modelData.s === 3 ? 12 : 0
                            Text {
                                Layout.fillWidth: true
                                text: modelData.l
                                font.pixelSize: Theme.fontBody
                                font.weight: modelData.s >= 2 ? Font.DemiBold : Font.Normal
                                color: modelData.s >= 1 ? T.text : T.textSec
                                elide: Text.ElideRight
                            }
                            Text {
                                text: (modelData.v < 0 ? "− " : "") + Bridge.money(Math.abs(modelData.v))
                                font.pixelSize: modelData.s === 3 ? Theme.fontSubtitle : Theme.fontBody
                                font.weight: modelData.s >= 2 ? Font.Bold : Font.Medium
                                color: modelData.s === 3 ? (modelData.v >= 0 ? T.successText : T.dangerText)
                                                          : modelData.v < 0 ? T.dangerText : T.text
                            }
                        }
                    }
                }
            }
        }

        // métodos de pago y tipos de pedido
        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.fillHeight: true
            title: "Ventas por método de pago"
            subtitle: "Importe cobrado"
            ColumnLayout {
                anchors.left: parent.left
                anchors.right: parent.right
                spacing: 20
                BarList {
                    Layout.fillWidth: true
                    model: page.r.byMethod || []
                    money: true
                }
                Text {
                    visible: (page.r.byMethod || []).length === 0
                    text: "Sin ventas en el periodo"
                    font.pixelSize: Theme.fontBody
                    color: T.textMuted
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: T.border }
                Text { text: "Por tipo de pedido"; font.pixelSize: Theme.fontNormal; font.weight: Font.DemiBold; color: T.text }
                BarList {
                    Layout.fillWidth: true
                    model: page.r.byOrderType || []
                    money: true
                    barColor: T.success
                }
            }
        }

        // top productos
        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 420
            title: "Productos más vendidos"
            subtitle: "Por unidades vendidas"
            actions: AppButton {
                variant: "ghost"; size: "small"; iconName: "download"; text: "Exportar"
                onClicked: page.exportAs("productos")
            }
            DataTable {
                anchors.fill: parent
                model: (page.r.topProducts || []).map(function (x, i) {
                    return { pos: i + 1, label: x.label, value: x.value, revenue: x.revenue }
                })
                paginated: false
                emptyIcon: "utensils"
                emptyTitle: "Sin ventas en el periodo"
                columns: [
                    { title: "#", role: "pos", px: 48, align: "center" },
                    { title: "Producto", role: "label", w: 3 },
                    { title: "Unidades", role: "value", w: 1.2, fmt: "qty", align: "right" },
                    { title: "Importe", role: "revenue", w: 1.4, fmt: "money", align: "right" }
                ]
            }
        }

        // gastos por categoría
        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 420
            title: "Gastos por categoría"
            subtitle: Bridge.money(page.r.expenses || 0) + " en el periodo"
            actions: AppButton {
                variant: "ghost"; size: "small"; iconName: "arrow-right"; text: "Ir a Gastos"
                onClicked: window.navigate("gastos")
            }
            BarList {
                anchors.left: parent.left
                anchors.right: parent.right
                model: page.r.expensesByCategory || []
                money: true
                barColor: T.warning
                maxRows: 8
            }
            EmptyState {
                anchors.fill: parent
                visible: (page.r.expensesByCategory || []).length === 0
                iconName: "wallet"
                title: "Sin gastos registrados"
                detail: "Los gastos del periodo aparecerán aquí."
                actionText: "Registrar gasto"
                onActionClicked: window.navigate("gastos")
            }
        }
    }

    FileDialog {
        id: exportDialog
        property string kind: "ventas"
        title: "Exportar reporte de " + kind
        fileMode: FileDialog.SaveFile
        nameFilters: ["Excel (*.xlsx)", "CSV (*.csv)"]
        defaultSuffix: "xlsx"
        onAccepted: {
            var res = Business.export_report(kind, selectedFile.toString(), page.dateFrom, page.dateTo)
            Bridge.notify(res.ok ? "Exportación lista" : "Error", res.message || "", res.ok ? "success" : "error")
        }
    }
}
