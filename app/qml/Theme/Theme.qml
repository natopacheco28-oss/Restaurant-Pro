pragma Singleton
import QtQuick

/*
 * Sistema de diseño de Restaurant Pro QML.
 * Expone tokens de espaciado/tipografía; los COLORES vienen del controlador
 * Python "T" (tema claro/oscuro conmutable en vivo, fuente única de estilos).
 */
QtObject {
    readonly property int pageMargin: 16
    readonly property int cardRadius: 8
    readonly property int cardPadding: 14
    readonly property int fieldHeight: 34
    readonly property int buttonHeight: 34
    readonly property int rowHeight: 42
    readonly property int topbarHeight: 56
    readonly property int navWidth: 84

    readonly property int fontTitle: 18
    readonly property int fontNormal: 14
    readonly property int fontSmall: 12
}
