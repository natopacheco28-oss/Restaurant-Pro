import QtQuick

/* Anillo de foco de 2 px (accesibilidad por teclado). */
Rectangle {
    id: ring
    property Item target: parent
    anchors.fill: ring.target
    color: "transparent"
    radius: 7
    border.color: T.accent
    border.width: target.activeFocus ? 2 : 0
    Behavior on border.width { NumberAnimation { duration: 90 } }
}
