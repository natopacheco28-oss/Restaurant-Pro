import QtQuick
import QtQuick.Layouts
import Theme

/*
 * Gráfica de barras verticales ligera (sin QtCharts): eje con 4 guías,
 * etiqueta bajo cada barra y valor al pasar el cursor.
 *   model: [{ label, value }]   money: formatea con Bridge.money
 *   highlightIndex: barra resaltada (p. ej. hoy), -1 = ninguna
 */
Item {
    id: root
    property var model: []
    property bool money: true
    property int highlightIndex: -1
    property color barColor: T.secondary
    property color highlightColor: T.accent
    implicitHeight: 220

    readonly property real maxValue: {
        var m = 0
        for (var i = 0; i < (model || []).length; i++) m = Math.max(m, Number(model[i].value) || 0)
        return m > 0 ? niceCeil(m) : 1
    }
    function niceCeil(v) {
        var p = Math.pow(10, Math.floor(Math.log(v) / Math.LN10))
        var n = v / p
        var step = n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10
        return step * p
    }
    function fmt(v) {
        if (!root.money) return Number(v).toLocaleString(Qt.locale(), "f", 0)
        if (v >= 10000) return "$" + (v / 1000).toLocaleString(Qt.locale(), "f", 0) + "k"
        if (v >= 1000) return "$" + (v / 1000).toLocaleString(Qt.locale(), "f", 1) + "k"
        return "$" + Number(v).toLocaleString(Qt.locale(), "f", 0)
    }

    readonly property int axisW: 48
    readonly property int labelH: 22

    // guías horizontales + escala
    Repeater {
        model: 5
        delegate: Item {
            required property int index
            x: 0
            width: root.width
            y: (root.height - root.labelH) * (1 - index / 4)
            Rectangle { x: root.axisW; width: parent.width - root.axisW; height: 1; color: index === 0 ? T.border : T.hover }
            Text {
                width: root.axisW - 8
                anchors.verticalCenter: parent.top
                horizontalAlignment: Text.AlignRight
                text: root.fmt(root.maxValue * index / 4)
                font.pixelSize: Theme.fontCaption
                color: T.textMuted
            }
        }
    }

    Row {
        id: bars
        x: root.axisW + 8
        width: root.width - x
        height: root.height
        readonly property int n: Math.max(1, (root.model || []).length)
        readonly property real slot: width / n
        Repeater {
            model: root.model
            delegate: Item {
                id: slotItem
                required property var modelData
                required property int index
                width: bars.slot
                height: bars.height
                readonly property real v: Number(modelData.value) || 0
                readonly property bool hot: index === root.highlightIndex
                Rectangle {
                    id: bar
                    width: Math.min(40, Math.max(8, slotItem.width * 0.56))
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: (root.height - root.labelH) - height
                    height: Math.max(slotItem.v > 0 ? 3 : 0, (root.height - root.labelH) * slotItem.v / root.maxValue)
                    radius: 4
                    color: slotItem.hot ? root.highlightColor : (hover.hovered ? T.accent : root.barColor)
                    opacity: slotItem.hot || hover.hovered ? 1 : 0.55
                    Behavior on height { NumberAnimation { duration: Theme.animSlow; easing.type: Easing.OutCubic } }
                    Behavior on opacity { NumberAnimation { duration: Theme.animFast } }
                }
                Rectangle {
                    visible: hover.hovered
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: Math.max(0, bar.y - height - 6)
                    width: tipText.implicitWidth + 14
                    height: 24
                    radius: 6
                    color: T.text
                    z: 5
                    Text {
                        id: tipText
                        anchors.centerIn: parent
                        text: root.money ? Bridge.money(slotItem.v) : String(slotItem.v)
                        font.pixelSize: Theme.fontCaption
                        font.weight: Font.DemiBold
                        color: T.white
                    }
                }
                Text {
                    width: parent.width
                    y: root.height - root.labelH + 6
                    horizontalAlignment: Text.AlignHCenter
                    text: slotItem.modelData.label
                    font.pixelSize: Theme.fontCaption
                    font.weight: slotItem.hot ? Font.DemiBold : Font.Normal
                    color: slotItem.hot ? T.text : T.textSec
                    elide: Text.ElideRight
                }
                HoverHandler { id: hover }
            }
        }
    }
}
