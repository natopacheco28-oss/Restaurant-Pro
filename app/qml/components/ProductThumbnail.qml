import QtQuick
import Theme

/*
 * Fotografía/miniatura de producto con recorte proporcional (cover),
 * esquinas redondeadas, carga asíncrona y caché (image://thumbs).
 * Sin foto → placeholder elegante con icono.
 * Tamaños normalizados: 40 (tabla) · 48 (listado) · 64 (producto) ·
 * 160×120 (tarjeta) · 320×240 (detalle).
 *   source: ruta guardada del producto (portable, absoluta o file://)
 */
Item {
    id: root
    property string source: ""
    property int radius: Math.min(width, height) >= 100 ? Theme.photoRadius : Theme.thumbRadius
    property string placeholderIcon: "utensils"

    implicitWidth: Theme.thumbList
    implicitHeight: Theme.thumbList

    readonly property bool hasPhoto: img.status === Image.Ready && root.source.length > 0

    Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: T.hover
        visible: !root.hasPhoto
        border.width: 1
        border.color: T.border
        Icon {
            anchors.centerIn: parent
            name: img.status === Image.Loading ? "image" : root.placeholderIcon
            size: Math.max(14, Math.min(32, Math.round(Math.min(root.width, root.height) * 0.38)))
            color: T.textMuted
        }
    }

    Image {
        id: img
        anchors.fill: parent
        asynchronous: true
        cache: true
        smooth: true
        mipmap: false
        fillMode: Image.PreserveAspectCrop
        visible: status === Image.Ready
        // Tamaño FÍSICO = lógico × escala de Windows → foto nítida
        readonly property real dpr: Screen.devicePixelRatio > 0 ? Screen.devicePixelRatio : 1
        sourceSize.width: Math.max(1, Math.round(root.width * dpr))
        sourceSize.height: Math.max(1, Math.round(root.height * dpr))
        source: root.source.length > 0 && root.width > 0 && root.height > 0
                ? "image://thumbs/" + Math.round(root.width) + "x" + Math.round(root.height)
                  + "r" + root.radius + "/" + encodeURIComponent(root.source)
                : ""
        opacity: status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.animBase } }
    }
}
