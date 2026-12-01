import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import QtCharts
import QtQuick.Dialogs
import Theme
import "../components"

/*
 * Estadísticas: KPIs de ventas y almacén, gráficas (línea, pastel, barras)
 * y top de productos. Rangos rápidos y rango personalizado + exportación.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property string preset: "7d"

    Component.onCompleted: Stats.refresh(page.preset)

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.cardGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Estadísticas"
            subtitle: "Ventas y almacén del periodo seleccionado"

            Repeater {
                model: [
                    { label: "Hoy", key: "0d" },
                    { label: "7 días", key: "7d" },
                    { label: "30 días", key: "30d" },
                    { label: "Este mes", key: "mes" }
                ]
                delegate: AppButton {
                    variant: page.preset === modelData.key ? "primary" : "subtle"
                    text: modelData.label
                    onClicked: {
                        page.preset = modelData.key
                        Stats.refresh(page.preset)
                    }
                }
            }

            AppButton {
                variant: "secondary"
                iconName: "download"
                text: "Exportar"
                onClicked: exportDialog.open()
            }
        }

        // ---------- KPIs de ventas ----------
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.cardGap
            KpiCard { title: "Ventas totales"; iconName: "banknote"; value: Bridge.money(Stats.kpiTotal); detail: "suma del periodo" }
            KpiCard { title: "Tickets"; iconName: "receipt"; value: String(Stats.kpiCount); detail: "ventas cobradas" }
            KpiCard { title: "Ticket promedio"; iconName: "trending-up"; value: Bridge.money(Stats.kpiAvg); accentKind: "success" }
            KpiCard { title: "Artículos vendidos"; iconName: "shopping-bag"; value: String(Stats.kpiItems); accentKind: "success" }
        }

        Flickable {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: chartsColumn.implicitHeight + 20
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            C.ScrollBar.vertical: C.ScrollBar {}

            ColumnLayout {
                id: chartsColumn
                width: scroll.width
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    // ---------- ventas por día ----------
                    ChartView {
                        id: byDayChart
                        Layout.fillWidth: true
                        Layout.preferredHeight: 260
                        backgroundColor: T.surface
                        backgroundRoundness: 8
                        title: "Ventas por día"
                        titleColor: T.text
                        titleFont.pixelSize: 13
                        legend.visible: false
                        antialiasing: true

                        ValueAxis { id: dayY; min: 0; labelsColor: T.textSec; gridLineColor: T.border; labelsFont.pixelSize: 10 }
                        BarCategoryAxis { id: dayX; labelsColor: T.textSec; gridVisible: false; labelsFont.pixelSize: 10; labelsAngle: -45 }

                        LineSeries {
                            id: daySeries
                            axisX: dayX
                            axisY: dayY
                            color: T.accent
                            width: 2
                            pointsVisible: true
                            pointLabelsVisible: false
                        }

                        Connections {
                            target: Stats
                            function onStatsChanged() {
                                var rows = Stats.byDay
                                var labels = []
                                daySeries.clear()
                                var maxV = 0
                                for (var i = 0; i < rows.length; i++) {
                                    labels.push(rows[i].label.slice(5))
                                    daySeries.append(i, rows[i].value)
                                    if (rows[i].value > maxV) maxV = rows[i].value
                                }
                                dayX.categories = labels
                                dayY.max = Math.max(1, maxV * 1.15)
                            }
                        }
                    }

                    // ---------- por método de pago ----------
                    ChartView {
                        id: methodChart
                        Layout.preferredWidth: (parent.width - 24) / 2
                        Layout.preferredHeight: 260
                        backgroundColor: T.surface
                        backgroundRoundness: 8
                        title: "Métodos de pago"
                        titleColor: T.text
                        titleFont.pixelSize: 13
                        legend.alignment: Qt.AlignRight
                        legend.labelColor: T.text
                        antialiasing: true

                        PieSeries {
                            id: methodSeries
                            holeSize: 0.55
                        }

                        Connections {
                            target: Stats
                            function onStatsChanged() {
                                methodSeries.clear()
                                var colors = [T.accent, T.success, T.warning, T.danger, T.textSec]
                                var rows = Stats.byMethod
                                for (var i = 0; i < rows.length && i < 5; i++) {
                                    var slice = methodSeries.append(
                                        rows[i].label, Math.max(0.0001, rows[i].value))
                                    slice.color = colors[i % colors.length]
                                    slice.borderColor = T.surface
                                    slice.labelVisible = false
                                }
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    // ---------- ventas por hora ----------
                    ChartView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 250
                        backgroundColor: T.surface
                        backgroundRoundness: 8
                        title: "Ventas por hora"
                        titleColor: T.text
                        titleFont.pixelSize: 13
                        legend.visible: false
                        antialiasing: true

                        ValueAxis { id: hourY; min: 0; labelsColor: T.textSec; gridLineColor: T.border; labelsFont.pixelSize: 10 }
                        BarCategoryAxis { id: hourX; labelsColor: T.textSec; gridVisible: false; labelsFont.pixelSize: 9 }

                        BarSeries {
                            id: hourSeries
                            axisX: hourX
                            axisY: hourY
                            barWidth: 0.7

                            Connections {
                                target: Stats
                                function onStatsChanged() {
                                    hourSeries.clear()
                                    var rows = Stats.byHour
                                    var labels = []
                                    var values = []
                                    var maxV = 0
                                    for (var i = 0; i < rows.length; i++) {
                                        labels.push(rows[i].label + "h")
                                        values.push(rows[i].value)
                                        if (rows[i].value > maxV) maxV = rows[i].value
                                    }
                                    var set = hourSeries.append("Ventas", values)
                                    if (set) set.color = T.accent
                                    hourX.categories = labels
                                    hourY.max = Math.max(1, maxV * 1.15)
                                }
                            }
                        }
                    }

                    // ---------- top productos ----------
                    Card {
                        title: "Top productos"
                        Layout.preferredWidth: (parent.width - 24) / 2
                        Layout.preferredHeight: 250
                        Layout.fillWidth: false

                        DataTable {
                            anchors.fill: parent
                            model: Stats.topModel
                            columns: [
                                { title: "#", role: "pos", w: 0.5, fmt: "int" },
                                { title: "Producto", role: "label", w: 2.8 },
                                { title: "Vendidos", role: "value", w: 1.2, fmt: "qty", align: "right" }
                            ]
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    // ---------- consumo por insumo ----------
                    ChartView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 250
                        backgroundColor: T.surface
                        backgroundRoundness: 8
                        title: "Consumo por insumo (ventas)"
                        titleColor: T.text
                        titleFont.pixelSize: 13
                        legend.visible: false
                        antialiasing: true

                        ValueAxis { id: consY; min: 0; labelsColor: T.textSec; gridLineColor: T.border; labelsFont.pixelSize: 10 }
                        BarCategoryAxis { id: consX; labelsColor: T.textSec; gridVisible: false; labelsFont.pixelSize: 9; labelsAngle: -45 }

                        BarSeries {
                            id: consSeries
                            axisX: consX
                            axisY: consY
                            barWidth: 0.7
                            Connections {
                                target: Stats
                                function onStatsChanged() {
                                    consSeries.clear()
                                    var rows = Stats.consumptionByIngredient
                                    var labels = []
                                    var values = []
                                    var maxV = 0
                                    for (var i = 0; i < rows.length; i++) {
                                        labels.push(rows[i].label)
                                        values.push(rows[i].value)
                                        if (rows[i].value > maxV) maxV = rows[i].value
                                    }
                                    var set = consSeries.append("Consumo", values)
                                    if (set) set.color = T.warning
                                    consX.categories = labels
                                    consY.max = Math.max(1, maxV * 1.15)
                                }
                            }
                        }
                    }

                    // ---------- merma por motivo ----------
                    ChartView {
                        Layout.preferredWidth: (parent.width - 24) / 2
                        Layout.preferredHeight: 250
                        backgroundColor: T.surface
                        backgroundRoundness: 8
                        title: "Merma por motivo"
                        titleColor: T.text
                        titleFont.pixelSize: 13
                        legend.alignment: Qt.AlignRight
                        legend.labelColor: T.text
                        antialiasing: true

                        PieSeries {
                            id: mermaSeries
                            holeSize: 0.55
                            Connections {
                                target: Stats
                                function onStatsChanged() {
                                    mermaSeries.clear()
                                    var colors = [T.danger, T.warning, T.accent, T.success, T.textSec]
                                    var rows = Stats.mermaByReason
                                    for (var i = 0; i < rows.length && i < 5; i++) {
                                        var slice = mermaSeries.append(
                                            rows[i].label, Math.max(0.0001, rows[i].value))
                                        slice.color = colors[i % colors.length]
                                        slice.borderColor = T.surface
                                        slice.labelVisible = false
                                    }
                                }
                            }
                        }
                    }
                }

                // ---------- almacén ----------
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    KpiCard { title: "Valor de inventario"; iconName: "warehouse"; value: Bridge.money(Stats.inventoryValue); accentKind: "success" }
                    KpiCard { title: "Stock bajo"; iconName: "triangle-alert"; value: String(Stats.lowCount); accentKind: Stats.lowCount > 0 ? "warning" : "success" }
                    KpiCard { title: "Valor de merma"; iconName: "trash-2"; value: Bridge.money(Stats.mermaValue); accentKind: Stats.mermaValue > 0 ? "danger" : "success" }
                    KpiCard { title: "Obsoletos"; iconName: "archive"; value: Bridge.money(Stats.staleValue); accentKind: Stats.staleValue > 0 ? "warning" : "success" }
                }
            }
        }
    }

    FileDialog {
        id: exportDialog
        title: "Exportar ventas del periodo"
        fileMode: FileDialog.SaveFile
        nameFilters: ["Excel (*.xlsx)", "CSV (*.csv)"]
        onAccepted: {
            var path = selectedFile.toString().replace("file:///", "").replace("file://", "")
            var r = Stats.export(path, Bridge.days_ago(), Bridge.today())
            Bridge.notify("Exportación", r.message || (r.ok ? "Archivo guardado" : ""),
                          r.ok ? "success" : "error")
        }
    }
}
