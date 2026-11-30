import QtQuick
import QtQuick.Layouts
import Theme

/*
 * Encabezado de página/sección: título 22 px, subtítulo 13 px y acciones
 * a la derecha. Si no caben, las acciones bajan a una segunda línea.
 */
Item {
    id: root
    property string title: ""
    property string subtitle: ""
    property int titleSize: Theme.fontPage
    default property alias actions: actionsRow.data

    // Ancho natural del bloque de título (medido en los textos, no en la
    // columna: su ancho depende del propio `stacked` → evita el ciclo).
    readonly property real titleNatural: Math.max(titleMetrics.advanceWidth,
                                                  subtitle.length > 0 ? subMetrics.advanceWidth : 0)
    readonly property bool stacked: width > 0 && actionsRow.implicitWidth > 0
                                    && Math.min(titleNatural, 360) + actionsRow.implicitWidth + 24 > width
    TextMetrics { id: titleMetrics; text: root.title
                  font.pixelSize: root.titleSize; font.weight: Font.DemiBold }
    TextMetrics { id: subMetrics; text: root.subtitle; font.pixelSize: Theme.fontBody }
    implicitHeight: stacked ? titleCol.implicitHeight + 12 + actionsRow.implicitHeight
                            : Math.max(titleCol.implicitHeight, actionsRow.implicitHeight)

    Column {
        id: titleCol
        anchors.left: parent.left
        anchors.right: root.stacked ? parent.right : actionsRow.left
        anchors.rightMargin: root.stacked ? 0 : 16
        anchors.verticalCenter: root.stacked ? undefined : parent.verticalCenter
        anchors.top: root.stacked ? parent.top : undefined
        spacing: 2
        Text {
            width: parent.width
            text: root.title
            font.pixelSize: root.titleSize
            font.weight: Font.DemiBold
            color: T.text
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            visible: root.subtitle.length > 0
            text: root.subtitle
            font.pixelSize: Theme.fontBody
            color: T.textSec
            elide: Text.ElideRight
        }
    }
    RowLayout {
        id: actionsRow
        anchors.right: root.stacked ? undefined : parent.right
        anchors.left: root.stacked ? parent.left : undefined
        anchors.verticalCenter: root.stacked ? undefined : parent.verticalCenter
        anchors.bottom: root.stacked ? parent.bottom : undefined
        spacing: 8
    }
}
