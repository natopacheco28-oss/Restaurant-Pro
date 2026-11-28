import QtQuick
import QtQuick.Controls as C

/* Campo de texto con etiqueta flotante arriba (opcional) y estilo claro/oscuro. */
C.TextField {
    id: control
    property string label: ""
    property string placeholderOverride: ""
    implicitHeight: 34
    selectByMouse: true
    font.pixelSize: 13
    color: enabled ? T.text : T.disabledText
    placeholderText: placeholderOverride

    background: Rectangle {
        radius: 6
        color: control.enabled ? T.fieldBg : T.disabledBg
        border.width: control.activeFocus ? 2 : 1
        border.color: control.activeFocus ? T.accent : T.border
        Behavior on border.color { ColorAnimation { duration: 120 } }
    }

    Text {
        visible: control.label.length > 0
        text: control.label
        font.pixelSize: 12
        color: T.textSec
        anchors { left: parent.left; bottom: parent.top; bottomMargin: 2 }
    }
}
