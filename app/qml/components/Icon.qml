import QtQuick
import Theme
import "lucide.js" as Lucide

/*
 * Icono lineal de la familia Lucide (única familia de iconos de la app).
 * Uso: Icon { name: "shopping-cart"; size: Theme.iconNav; color: T.accent }
 * Tamaños normalizados: menú 20 · botones 16 · acciones principales 18.
 */
Text {
    id: root
    property string name: ""
    property int size: Theme.iconButton

    width: size
    height: size
    text: Lucide.glyph(name)
    font.family: Theme.iconFamily
    font.pixelSize: size
    color: T.textSec
    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
    lineHeightMode: Text.FixedHeight
    lineHeight: size
    renderType: Text.QtRendering
    Accessible.ignored: true
}
