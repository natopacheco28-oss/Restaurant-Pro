import QtQuick
import QtQuick.Layouts

/* Tarjeta KPI: título, valor grande y detalle secundario. */
Rectangle {
    id: root
    property string title: ""
    property string value: ""
    property string detail: ""
    property string accentKind: "accent"

    Layout.fillWidth: true
    Layout.preferredHeight: 96
    radius: 8
    color: T.surface
    border.width: 1
    border.color: T.border

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 4

        Text {
            text: root.title
            font.pixelSize: 12
            color: T.textSec
        }
        Text {
            text: root.value
            font.pixelSize: 24
            font.weight: Font.Bold
            color: root.accentKind === "success" ? T.success
                 : root.accentKind === "danger" ? T.danger
                 : root.accentKind === "warning" ? T.warning : T.text
        }
        Text {
            visible: root.detail.length > 0
            text: root.detail
            font.pixelSize: 12
            color: T.textSec
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
    }

    Rectangle {
        width: 4; height: 40; radius: 2
        anchors { left: parent.left; leftMargin: 0; verticalCenter: parent.verticalCenter }
        color: root.accentKind === "success" ? T.success
             : root.accentKind === "danger" ? T.danger
             : root.accentKind === "warning" ? T.warning : T.accent
    }
}
