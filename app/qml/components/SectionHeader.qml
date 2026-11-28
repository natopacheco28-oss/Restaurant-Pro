import QtQuick

/* Título de sección con subtítulo y acción a la derecha. */
Rectangle {
    id: root
    property string title: ""
    property string subtitle: ""
    default property alias actions: actionsRow.data
    color: "transparent"

    height: 44
    Row {
        anchors { left: parent.left; verticalCenter: parent.verticalCenter }
        spacing: 10
        Column {
            Text { text: root.title; font.pixelSize: 20; font.weight: Font.Bold; color: T.text }
            Text { visible: root.subtitle.length > 0; text: root.subtitle; font.pixelSize: 12; color: T.textSec }
        }
    }
    Row {
        id: actionsRow
        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
        spacing: 8
    }
}
