import QtQuick
import QtQuick.Layouts

/* Estado vacío para listas y cuadrículas. */
ColumnLayout {
    id: root
    property string glyph: "📭"
    property string title: "Sin datos"
    property string detail: ""
    spacing: 6
    width: 320

    Text {
        Layout.alignment: Qt.AlignHCenter
        text: root.glyph
        font.pixelSize: 34
        opacity: 0.55
    }
    Text {
        Layout.alignment: Qt.AlignHCenter
        text: root.title
        font.pixelSize: 15
        font.weight: Font.DemiBold
        color: T.textSec
    }
    Text {
        Layout.alignment: Qt.AlignHCenter
        visible: root.detail.length > 0
        text: root.detail
        font.pixelSize: 12
        color: T.textSec
        opacity: 0.8
        horizontalAlignment: Text.AlignHCenter
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }
}
