import QtQuick
import QtQuick.Controls as C
import Theme

/* Interruptor (on/off) con la paleta de Restaurant Pro: azul activo,
   gris inactivo, animación de 160 ms y anillo de foco accesible. */
C.Switch {
    id: control
    hoverEnabled: true
    font.pixelSize: Theme.fontBody
    spacing: 10
    padding: 0

    indicator: Rectangle {
        implicitWidth: 40
        implicitHeight: 22
        x: control.leftPadding
        y: parent.height / 2 - height / 2
        radius: height / 2
        color: !control.enabled ? T.disabledBg
             : control.checked ? (control.pressed ? T.accentPressed : T.accent)
             : (control.hovered ? T.borderStrong : "#CBD5E1")
        Behavior on color { ColorAnimation { duration: Theme.animBase } }
        Rectangle {
            width: 18; height: 18; radius: 9
            y: 2
            x: control.checked ? parent.width - width - 2 : 2
            color: T.white
            border.width: 1
            border.color: control.checked ? Qt.darker(T.accent, 1.05) : T.border
            Behavior on x { NumberAnimation { duration: Theme.animBase; easing.type: Easing.OutCubic } }
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: height / 2
            color: "transparent"
            border.width: 2
            border.color: Qt.rgba(0.231, 0.51, 0.965, 0.45)
            visible: control.visualFocus
        }
    }
    contentItem: Text {
        leftPadding: control.indicator.width + (control.text.length > 0 ? control.spacing : 0)
        text: control.text
        font: control.font
        color: control.enabled ? T.text : T.disabledText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
}
