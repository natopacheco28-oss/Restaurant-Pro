import QtQuick
import QtQuick.Controls as C
import Theme

/*
 * Contenedor de página: carga la página la primera vez que se visita
 * (arranque rápido), aplica el margen interno de 24 px y, si la ventana
 * es más baja que el mínimo útil de la página, permite desplazamiento
 * vertical en lugar de cortar o encimar elementos.
 */
Flickable {
    id: host
    property alias sourceComponent: loader.sourceComponent
    property alias item: loader.item
    property bool active: false
    property int minContentHeight: Theme.pageMinContentHeight

    clip: true
    contentWidth: width
    contentHeight: Math.max(height, minContentHeight)
    boundsBehavior: Flickable.StopAtBounds
    interactive: contentHeight > height
    C.ScrollBar.vertical: C.ScrollBar { policy: host.interactive ? C.ScrollBar.AsNeeded : C.ScrollBar.AlwaysOff }

    Loader {
        id: loader
        width: host.width
        height: host.contentHeight
        active: host.active
        asynchronous: false
    }
}
