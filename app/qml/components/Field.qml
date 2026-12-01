import QtQuick
import QtQuick.Controls as C
import Theme

/*
 * Campo de texto (40 px, radio 8, padding 12, texto 13 px).
 *   label: etiqueta opcional sobre el campo (preferir FormField)
 *   placeholderOverride: texto de ayuda dentro del campo
 *   iconName: icono Lucide a la izquierda (búsquedas)
 *   error: marca el campo en rojo
 */
C.TextField {
    id: control
    property string label: ""
    property string placeholderOverride: ""
    property string iconName: ""
    property bool error: false
    property color fillColor: enabled ? T.fieldBg : T.disabledBg

    implicitHeight: Theme.fieldHeight
    implicitWidth: 200
    selectByMouse: true
    font.pixelSize: Theme.fontBody
    color: enabled ? T.text : T.disabledText
    placeholderText: placeholderOverride
    placeholderTextColor: T.textMuted
    selectionColor: Qt.rgba(0.145, 0.388, 0.921, 0.25)
    selectedTextColor: T.text
    leftPadding: iconName.length > 0 ? Theme.fieldPaddingH + Theme.iconButton + 8
                                     : Theme.fieldPaddingH
    rightPadding: Theme.fieldPaddingH
    verticalAlignment: TextInput.AlignVCenter
    hoverEnabled: true

    background: Rectangle {
        radius: Theme.fieldRadius
        color: control.fillColor
        border.width: 1
        border.color: control.error ? T.danger
                    : control.activeFocus ? T.accent
                    : control.hovered ? T.borderStrong : T.border
        Behavior on border.color { ColorAnimation { duration: Theme.animFast } }
        // halo de foco
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: Theme.fieldRadius + 3
            color: "transparent"
            border.width: 3
            border.color: control.error ? Qt.rgba(0.863, 0.149, 0.149, 0.15)
                                        : Qt.rgba(0.145, 0.388, 0.921, 0.15)
            visible: control.activeFocus
        }
        Icon {
            visible: control.iconName.length > 0
            name: control.iconName
            size: Theme.iconButton
            color: control.activeFocus ? T.accent : T.textMuted
            anchors { left: parent.left; leftMargin: Theme.fieldPaddingH
                      verticalCenter: parent.verticalCenter }
        }
    }

    Text {
        visible: control.label.length > 0
        text: control.label
        font.pixelSize: Theme.fontSmall
        font.weight: Font.Medium
        color: T.textSec
        anchors { left: parent.left; bottom: parent.top; bottomMargin: 4 }
    }
}
