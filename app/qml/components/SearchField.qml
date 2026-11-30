import QtQuick
import QtQuick.Controls as C
import Theme

/*
 * Buscador con icono, botón de limpiar y señal con retardo (debounce).
 *   compact: 36 px (barra superior) en vez de 40 px
 *   searched(text): se emite 220 ms después de dejar de escribir
 */
Field {
    id: control
    property bool compact: false
    property int debounce: 220
    signal searched(string text)

    iconName: "search"
    implicitHeight: compact ? Theme.searchHeight : Theme.fieldHeight
    font.pixelSize: Theme.fontBody
    rightPadding: text.length > 0 ? 34 : Theme.fieldPaddingH
    fillColor: compact && !activeFocus ? T.subtle : T.fieldBg

    onTextChanged: debounceTimer.restart()
    Timer {
        id: debounceTimer
        interval: control.debounce
        onTriggered: control.searched(control.text)
    }
    Keys.onEscapePressed: control.clear()

    IconButton {
        visible: control.text.length > 0
        anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
        width: 26; height: 26
        iconName: "x"
        iconSize: 14
        tip: "Limpiar búsqueda"
        focusPolicy: Qt.NoFocus
        onClicked: { control.clear(); control.forceActiveFocus() }
    }
}
