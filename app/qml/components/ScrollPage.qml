import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme

/*
 * Página con desplazamiento vertical propio (Inicio, Reportes, Ayuda…).
 * Margen de 24 px y separación de 24 px entre secciones. El contenido se
 * coloca en una columna que ocupa todo el ancho disponible.
 *   ScrollPage { SectionHeader { … }  GridLayout { … } }
 */
Item {
    id: root
    default property alias content: column.data
    property int spacing: Theme.sectionGap
    property int margin: Theme.pageMargin
    readonly property real contentWidth: column.width
    property alias flickable: flick

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.implicitHeight + root.margin * 2
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        C.ScrollBar.vertical: C.ScrollBar { policy: flick.contentHeight > flick.height ? C.ScrollBar.AsNeeded : C.ScrollBar.AlwaysOff }

        ColumnLayout {
            id: column
            x: root.margin
            y: root.margin
            width: flick.width - root.margin * 2
            spacing: root.spacing
        }
    }
}
