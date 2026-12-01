import QtQuick
import QtQuick.Layouts
import Theme

/*
 * Campo de formulario: etiqueta (12 px) + control + ayuda / error.
 * El control hijo ocupa todo el ancho disponible.
 *   FormField { label: "Nombre"; required: true; Field { … } }
 */
ColumnLayout {
    id: root
    property string label: ""
    property string helper: ""
    property string error: ""
    property bool required: false
    default property alias content: holder.data

    spacing: 6
    Layout.fillWidth: true

    Text {
        visible: root.label.length > 0
        text: root.label + (root.required ? "  *" : "")
        font.pixelSize: Theme.fontSmall
        font.weight: Font.Medium
        color: T.navText
        Layout.fillWidth: true
        elide: Text.ElideRight
    }
    Item {
        id: holder
        Layout.fillWidth: true
        implicitHeight: childrenRect.height
        implicitWidth: children.length > 0 ? children[0].implicitWidth : 0
        onChildrenChanged: {
            for (var i = 0; i < children.length; i++) {
                var c = children[i]
                c.width = Qt.binding(function () { return holder.width })
            }
        }
        onWidthChanged: {
            for (var i = 0; i < children.length; i++)
                children[i].width = holder.width
        }
    }
    Text {
        visible: text.length > 0
        text: root.error.length > 0 ? root.error : root.helper
        font.pixelSize: Theme.fontSmall
        color: root.error.length > 0 ? T.danger : T.textSec
        wrapMode: Text.WordWrap
        Layout.fillWidth: true
    }
}
