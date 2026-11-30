import QtQuick
import QtQuick.Controls as C
import Theme

/* Selector numérico (40 px, radio 8) con botones − / + integrados. */
C.SpinBox {
    id: control
    editable: true
    hoverEnabled: true
    implicitHeight: Theme.fieldHeight
    implicitWidth: 140
    font.pixelSize: Theme.fontBody
    leftPadding: Theme.fieldHeight
    rightPadding: Theme.fieldHeight

    background: Rectangle {
        radius: Theme.fieldRadius
        color: control.enabled ? T.fieldBg : T.disabledBg
        border.width: control.activeFocus ? 2 : 1
        border.color: control.activeFocus ? T.accent : (control.hovered ? T.borderStrong : T.border)
    }
    contentItem: TextInput {
        text: control.displayText
        font: control.font
        color: control.enabled ? T.text : T.disabledText
        horizontalAlignment: Qt.AlignHCenter
        verticalAlignment: Qt.AlignVCenter
        readOnly: !control.editable
        validator: control.validator
        inputMethodHints: Qt.ImhFormattedNumbersOnly
        selectByMouse: true
        selectionColor: Qt.rgba(0.145, 0.388, 0.921, 0.25)
    }
    down.indicator: Rectangle {
        x: 1; y: 1
        width: Theme.fieldHeight - 2; height: control.height - 2
        radius: Theme.fieldRadius - 1
        color: control.down.pressed ? T.pressed : control.down.hovered ? T.hover : "transparent"
        Icon { anchors.centerIn: parent; name: "minus"; size: Theme.iconButton
               color: control.value > control.from ? T.text : T.disabledText }
    }
    up.indicator: Rectangle {
        x: control.width - width - 1; y: 1
        width: Theme.fieldHeight - 2; height: control.height - 2
        radius: Theme.fieldRadius - 1
        color: control.up.pressed ? T.pressed : control.up.hovered ? T.hover : "transparent"
        Icon { anchors.centerIn: parent; name: "plus"; size: Theme.iconButton
               color: control.value < control.to ? T.text : T.disabledText }
    }
}
