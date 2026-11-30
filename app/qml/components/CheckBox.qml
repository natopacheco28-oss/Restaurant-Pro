import QtQuick
import QtQuick.Controls as C
import Theme

/* Casilla de verificación (18 px, radio 5) con la paleta clara. */
C.CheckBox {
    id: control
    hoverEnabled: true
    font.pixelSize: Theme.fontBody
    spacing: 10

    indicator: Rectangle {
        implicitWidth: 18
        implicitHeight: 18
        x: control.leftPadding
        y: parent.height / 2 - height / 2
        radius: 5
        color: !control.enabled ? T.disabledBg : control.checked ? T.accent : T.surface
        border.width: control.checked && control.enabled ? 0 : 1
        border.color: control.hovered ? T.accent : T.borderStrong
        Behavior on color { ColorAnimation { duration: Theme.animFast } }
        Icon {
            anchors.centerIn: parent
            visible: control.checked
            name: "check"
            size: 13
            color: control.enabled ? T.white : T.disabledText
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: 7
            color: "transparent"
            border.width: 2
            border.color: Qt.rgba(0.231, 0.51, 0.965, 0.45)
            visible: control.visualFocus
        }
    }
    contentItem: Text {
        leftPadding: control.indicator.width + control.spacing
        text: control.text
        font: control.font
        color: control.enabled ? T.text : T.disabledText
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.WordWrap
    }
}
