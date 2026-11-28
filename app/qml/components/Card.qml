import QtQuick

/*
 * Tarjeta superficie de 8 px de radio con título opcional.
 * El contenido (default property) se coloca con `anchors.fill: parent`
 * dentro del área útil (padding de 14 px).
 */
Rectangle {
    id: root
    default property alias content: contentArea.data
    property string title: ""
    property alias subtitle: subtitleLabel.text

    radius: 8
    color: T.surface
    border.width: 1
    border.color: T.border

    Text {
        id: titleLabel
        visible: root.title.length > 0
        x: 14
        y: 12
        text: root.title
        font.pixelSize: 15
        font.weight: Font.DemiBold
        color: T.text
    }
    Text {
        id: subtitleLabel
        visible: text.length > 0
        x: 14
        y: titleLabel.visible ? titleLabel.y + titleLabel.height + 2 : 12
        font.pixelSize: 12
        color: T.textSec
    }

    Item {
        id: contentArea
        anchors {
            left: parent.left
            right: parent.right
            top: parent.top
            bottom: parent.bottom
            margins: 14
            topMargin: titleLabel.visible
                       ? (subtitleLabel.visible
                          ? subtitleLabel.y + subtitleLabel.height + 8
                          : titleLabel.y + titleLabel.height + 8)
                       : 14
        }
    }
}
