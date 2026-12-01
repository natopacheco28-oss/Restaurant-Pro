import QtQuick
import QtQuick.Layouts
import Theme

/*
 * Lista de barras horizontales (top productos, gastos por categoría…).
 *   model: [{ label, value, detail? }]   money: valor como dinero
 */
ColumnLayout {
    id: root
    property var model: []
    property bool money: false
    property string unit: ""
    property color barColor: T.accent
    property int maxRows: 6
    spacing: 12

    readonly property real maxValue: {
        var m = 0
        for (var i = 0; i < (model || []).length; i++) m = Math.max(m, Number(model[i].value) || 0)
        return m > 0 ? m : 1
    }

    Repeater {
        model: (root.model || []).slice(0, root.maxRows)
        delegate: ColumnLayout {
            required property var modelData
            required property int index
            Layout.fillWidth: true
            spacing: 6
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text {
                    Layout.fillWidth: true
                    text: modelData.label
                    font.pixelSize: Theme.fontBody
                    color: T.text
                    elide: Text.ElideRight
                }
                Text {
                    text: root.money ? Bridge.money(Number(modelData.value))
                                     : Number(modelData.value).toLocaleString(Qt.locale(), "f", 0) + (root.unit ? " " + root.unit : "")
                    font.pixelSize: Theme.fontBody
                    font.weight: Font.DemiBold
                    color: T.text
                }
            }
            Rectangle {
                Layout.fillWidth: true
                height: 6
                radius: 3
                color: T.hover
                Rectangle {
                    width: parent.width * (Number(modelData.value) || 0) / root.maxValue
                    height: parent.height
                    radius: 3
                    color: root.barColor
                    opacity: 1 - index * 0.1
                    Behavior on width { NumberAnimation { duration: Theme.animSlow; easing.type: Easing.OutCubic } }
                }
            }
        }
    }
}
