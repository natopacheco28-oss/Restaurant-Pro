import QtQuick
import QtQuick.Layouts
import Theme

/* Estado de carga: indicador giratorio discreto con texto. */
ColumnLayout {
    id: root
    property string text: "Cargando…"
    property bool running: visible
    spacing: 10
    width: 240

    Icon {
        Layout.alignment: Qt.AlignHCenter
        name: "loader-circle"
        size: 28
        color: T.accent
        RotationAnimator on rotation {
            running: root.running
            loops: Animation.Infinite
            from: 0; to: 360; duration: 900
        }
    }
    Text {
        Layout.alignment: Qt.AlignHCenter
        text: root.text
        font.pixelSize: Theme.fontBody
        color: T.textSec
    }
}
