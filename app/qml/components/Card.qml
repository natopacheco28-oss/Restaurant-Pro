import QtQuick
import Theme

/*
 * Tarjeta del sistema de diseño: blanco, borde 1 px #E2E8F0, radio 12,
 * padding 20 (16 en modo compacto) y sombra muy suave.
 *   title / subtitle: encabezado opcional
 *   actions: elementos alineados a la derecha del encabezado
 * El contenido (default property) se coloca con `anchors.fill: parent`.
 */
Rectangle {
    id: root
    default property alias content: contentArea.data
    property alias actions: actionsRow.data
    property string title: ""
    property alias subtitle: subtitleLabel.text
    property bool compact: false
    property bool elevated: false
    readonly property int pad: compact ? Theme.cardPaddingCompact : Theme.cardPadding

    // Alto natural = encabezado + el hijo más alto (implicitHeight) + padding,
    // para tarjetas dentro de layouts sin alto fijo.
    readonly property real contentImplicitHeight: {
        var h = 0
        var kids = contentArea.children
        for (var i = 0; i < kids.length; i++)
            if (kids[i].visible) h = Math.max(h, kids[i].implicitHeight)
        return h
    }
    implicitHeight: contentArea.anchors.topMargin + contentImplicitHeight + pad

    radius: Theme.cardRadius
    color: T.surface
    border.width: 1
    border.color: T.border

    // sombra sutil
    Rectangle {
        z: -1
        anchors.fill: parent
        anchors.topMargin: root.elevated ? 3 : 1
        anchors.bottomMargin: root.elevated ? -3 : -1
        radius: root.radius
        color: T.shadow
        opacity: root.elevated ? 1 : 0.5
    }

    Text {
        id: titleLabel
        visible: root.title.length > 0
        anchors { left: parent.left; leftMargin: root.pad
                  right: actionsRow.left; rightMargin: 12 }
        y: root.pad - 2
        text: root.title
        font.pixelSize: Theme.fontSubtitle
        font.weight: Font.DemiBold
        color: T.text
        elide: Text.ElideRight
    }
    Text {
        id: subtitleLabel
        visible: text.length > 0
        anchors { left: parent.left; leftMargin: root.pad
                  right: actionsRow.left; rightMargin: 12 }
        y: titleLabel.visible ? titleLabel.y + titleLabel.height + 2 : root.pad - 2
        font.pixelSize: Theme.fontSmall
        color: T.textSec
        elide: Text.ElideRight
    }
    Row {
        id: actionsRow
        anchors { right: parent.right; rightMargin: root.pad }
        y: root.pad - 8
        spacing: 8
        height: children.length > 0 ? childrenRect.height : 0
    }

    Item {
        id: contentArea
        readonly property real headerBottom: Math.max(
            subtitleLabel.visible ? subtitleLabel.y + subtitleLabel.height
            : titleLabel.visible ? titleLabel.y + titleLabel.height : 0,
            actionsRow.children.length > 0 ? actionsRow.y + actionsRow.height : 0)
        anchors {
            left: parent.left
            right: parent.right
            top: parent.top
            bottom: parent.bottom
            margins: root.pad
            topMargin: headerBottom > 0 ? headerBottom + 14 : root.pad
        }
    }
}
