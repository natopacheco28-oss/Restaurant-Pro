import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

/*
 * Diálogo modal reutilizable (superficie con radio 12 y overlay).
 * Uso: { title: "..."; standardButtons: ...; ...contenido }
 */
C.Dialog {
    id: control
    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    dim: false
    padding: 0

    background: Rectangle {
        radius: 12
        color: T.surface
        border.width: 1
        border.color: T.border
    }

    header: ColumnLayout {
        spacing: 2
        Text {
            Layout.leftMargin: 18; Layout.topMargin: 16; Layout.rightMargin: 18
            text: control.title
            font.pixelSize: 16; font.weight: Font.DemiBold; color: T.text
        }
        Rectangle { Layout.fillWidth: true; Layout.topMargin: 12; height: 1; color: T.border }
    }

    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 140 }
        NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: 140; easing.type: Easing.OutCubic }
    }
    exit: Transition {
        NumberAnimation { property: "opacity"; to: 0; duration: 110 }
        NumberAnimation { property: "scale"; to: 0.97; duration: 110 }
    }
}
