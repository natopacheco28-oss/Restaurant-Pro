import QtQuick
import QtQuick.Layouts
import Theme

/*
 * Tarjeta estadística: icono 20 px en recuadro, etiqueta 12 px,
 * valor 26 px y descripción secundaria 12 px.
 *   kind: accent | success | warning | danger
 *   clicked(): opcional (la tarjeta se vuelve interactiva)
 */
Rectangle {
    id: root
    property string title: ""
    property string value: ""
    property string detail: ""
    property string iconName: "chart-column"
    property string kind: "accent"
    property bool interactive: false
    signal clicked()

    readonly property color tone: kind === "success" ? T.success
                                : kind === "danger" ? T.danger
                                : kind === "warning" ? T.warning : T.accent
    readonly property color toneBg: kind === "success" ? T.successBg
                                  : kind === "danger" ? T.dangerBg
                                  : kind === "warning" ? T.warningBg : T.infoBg

    Layout.fillWidth: true
    implicitHeight: 116
    implicitWidth: 220
    radius: Theme.cardRadius
    color: T.surface
    border.width: 1
    border.color: root.interactive && mouse.containsMouse ? T.borderStrong : T.border
    Behavior on border.color { ColorAnimation { duration: Theme.animFast } }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.cardPadding
        anchors.topMargin: 18
        anchors.bottomMargin: 16
        spacing: 6

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Text {
                Layout.fillWidth: true
                text: root.title
                font.pixelSize: Theme.fontSmall
                font.weight: Font.Medium
                color: T.textSec
                elide: Text.ElideRight
            }
            Rectangle {
                Layout.preferredWidth: 34
                Layout.preferredHeight: 34
                radius: 8
                color: root.toneBg
                Icon {
                    anchors.centerIn: parent
                    name: root.iconName
                    size: Theme.iconStat
                    color: root.tone
                }
            }
        }
        Text {
            Layout.fillWidth: true
            text: root.value
            font.pixelSize: Theme.fontStat
            font.weight: Font.DemiBold
            color: T.text
            elide: Text.ElideRight
            fontSizeMode: Text.HorizontalFit
            minimumPixelSize: 18
        }
        Text {
            visible: root.detail.length > 0
            Layout.fillWidth: true
            text: root.detail
            font.pixelSize: Theme.fontSmall
            color: T.textSec
            elide: Text.ElideRight
        }
        Item { Layout.fillHeight: true }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        enabled: root.interactive
        hoverEnabled: root.interactive
        cursorShape: root.interactive ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: root.clicked()
    }
}
