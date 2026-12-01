import QtQuick
import QtQuick.Controls as C

/* Separador de menú (1 px #E2E8F0). */
C.MenuSeparator {
    topPadding: 4
    bottomPadding: 4
    contentItem: Rectangle { implicitHeight: 1; color: T.border }
}
