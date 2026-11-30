import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme

/*
 * Ventana de diálogo modal del sistema de diseño.
 * Centrada, radio 12, padding 24, título 18 px, fondo atenuado y
 * animación de aparición (160 ms). Se adapta a la ventana: nunca sale
 * de la pantalla aunque se pida un tamaño mayor.
 *   preferredWidth / preferredHeight: tamaño deseado (480–600 habitual)
 *   title: si se define, se muestra el encabezado con botón de cerrar
 */
C.Dialog {
    id: control
    property int preferredWidth: Theme.dialogWidth
    property int preferredHeight: 0
    property bool showClose: true

    parent: C.Overlay.overlay
    anchors.centerIn: parent
    modal: true
    dim: true
    focus: true
    padding: Theme.dialogPadding
    topPadding: header && header.visible ? 4 : Theme.dialogPadding

    width: Math.min(preferredWidth, parent ? parent.width - 48 : preferredWidth)
    height: Math.min(preferredHeight > 0 ? preferredHeight : implicitHeight,
                     parent ? parent.height - 48 : 100000)

    C.Overlay.modal: Rectangle {
        color: T.overlay
        Behavior on opacity { NumberAnimation { duration: Theme.animBase } }
    }

    background: Rectangle {
        radius: Theme.dialogRadius
        color: T.surface
        border.width: 1
        border.color: T.border
        Rectangle {
            z: -1
            anchors.fill: parent
            anchors.topMargin: 8
            anchors.bottomMargin: -12
            anchors.leftMargin: -4
            anchors.rightMargin: -4
            radius: Theme.dialogRadius + 4
            color: "#1F0F172A"
        }
    }

    header: Item {
        visible: control.title.length > 0
        implicitHeight: visible ? 64 : 0
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: Theme.dialogPadding
            anchors.rightMargin: 16
            Text {
                Layout.fillWidth: true
                text: control.title
                font.pixelSize: Theme.fontTitle
                font.weight: Font.DemiBold
                color: T.text
                elide: Text.ElideRight
            }
            IconButton {
                visible: control.showClose
                iconName: "x"
                tip: "Cerrar"
                onClicked: control.close()
            }
        }
    }

    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.animBase }
        NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: Theme.animBase
                          easing.type: Easing.OutCubic }
    }
    exit: Transition {
        NumberAnimation { property: "opacity"; to: 0; duration: Theme.animFast }
        NumberAnimation { property: "scale"; to: 0.98; duration: Theme.animFast }
    }
}
