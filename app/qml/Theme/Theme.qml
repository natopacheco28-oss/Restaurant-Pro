pragma Singleton
import QtQuick

/*
 * Restaurant Pro — CLEAN MINIMAL UI · Professional Business Edition.
 *
 * Tokens GLOBALES de diseño (métricas, tipografía, animación e iconos).
 * Los COLORES viven en el controlador Python «T» (paleta clara única,
 * ver app/bridge/controllers.py → LIGHT) para que QML y Python compartan
 * la misma fuente. Todas las medidas están en píxeles LÓGICOS: Qt aplica
 * el escalado de Windows (100/125/150/200 %) automáticamente.
 *
 * Regla de oro: ningún componente ni página usa números mágicos de
 * tamaño/espaciado; todo sale de aquí.
 */
QtObject {
    id: theme

    // ---------- estructura general ----------
    readonly property int topbarHeight: 64
    readonly property int sidebarWidth: 248
    readonly property int sidebarCompactWidth: 76
    readonly property int sidebarPadding: 12
    readonly property int pageMargin: 24          // margen interno del contenido
    readonly property int sectionGap: 24          // separación entre secciones
    readonly property int cardGap: 16             // separación entre tarjetas
    // Por debajo de este ancho de ventana el menú se contrae solo
    readonly property int autoCompactBelow: 1200
    // Altura mínima del contenido de una página antes de desplazarse
    readonly property int pageMinContentHeight: 520

    // ---------- radios y bordes ----------
    readonly property int cardRadius: 12
    readonly property int buttonRadius: 8
    readonly property int fieldRadius: 8
    readonly property int thumbRadius: 8
    readonly property int photoRadius: 10
    readonly property int dialogRadius: 12
    readonly property int borderWidth: 1

    // ---------- tarjetas ----------
    readonly property int cardPadding: 20
    readonly property int cardPaddingCompact: 16

    // ---------- botones (alturas normalizadas) ----------
    readonly property int buttonSmall: 32
    readonly property int buttonHeight: 38       // estándar
    readonly property int buttonPrimary: 42
    readonly property int buttonLarge: 46
    readonly property int buttonPaddingH: 14

    // ---------- campos / formularios ----------
    readonly property int fieldHeight: 40
    readonly property int fieldPaddingH: 12
    readonly property int formRowGap: 16          // 14–18 px entre campos

    // ---------- tablas ----------
    readonly property int tableHeaderHeight: 44
    readonly property int rowHeight: 52

    // ---------- navegación ----------
    readonly property int navItemHeight: 44
    readonly property int navItemGap: 4
    readonly property int navGroupGap: 18
    readonly property int logoSize: 36
    readonly property int avatarSize: 32
    readonly property int searchWidth: 260
    readonly property int searchHeight: 36

    // ---------- iconos (Lucide, una sola familia) ----------
    readonly property int iconNav: 20
    readonly property int iconButton: 16
    readonly property int iconAction: 18
    readonly property int iconStat: 20

    // ---------- miniaturas de productos ----------
    readonly property int thumbTable: 40
    readonly property int thumbList: 48
    readonly property int thumbProduct: 64
    readonly property int photoCardWidth: 160
    readonly property int photoCardHeight: 120
    readonly property int photoDetailWidth: 320
    readonly property int photoDetailHeight: 240

    // ---------- punto de venta ----------
    readonly property int posCardMinWidth: 150
    readonly property int posCardMaxWidth: 190
    readonly property int posCardHeight: 220
    readonly property int posPhotoHeight: 104
    readonly property int posCartWidth: 360

    // ---------- diálogos ----------
    readonly property int dialogWidth: 520
    readonly property int dialogPadding: 24

    // ---------- tipografía ----------
    readonly property int fontCaption: 11         // títulos de grupo
    readonly property int fontSmall: 12
    readonly property int fontBody: 13
    readonly property int fontNormal: 14
    readonly property int fontSubtitle: 15
    readonly property int fontLarge: 16
    readonly property int fontTitle: 18           // títulos de diálogo
    readonly property int fontPage: 22            // título de página
    readonly property int fontStat: 26            // valor de tarjeta estadística
    readonly property int fontBrand: 17

    // ---------- animación (discreta, 120–200 ms) ----------
    readonly property int animFast: 120
    readonly property int animBase: 160
    readonly property int animSlow: 200

    // ---------- compatibilidad con nombres anteriores ----------
    readonly property int navWidth: sidebarWidth

    // ---------- fuente de iconos ----------
    readonly property FontLoader iconLoader: FontLoader {
        source: Qt.resolvedUrl("../fonts/lucide.ttf")
    }
    readonly property string iconFamily: iconLoader.status === FontLoader.Ready
                                         ? iconLoader.name : "lucide"
}
