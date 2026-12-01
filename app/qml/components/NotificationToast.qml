import QtQuick
import QtQuick.Layouts
import Theme

/* Notificación emergente con auto-cierre (success | error | warning | info). */
Rectangle {
    id: root
    property string toastTitle: ""
    property string toastMessage: ""
    property string kind: "info"
    property int timeout: 4200
    signal closed()

    readonly property color tone: kind === "success" ? T.success
                                : kind === "error" ? T.danger
                                : kind === "warning" ? T.warning : T.accent
    readonly property color toneBg: kind === "success" ? T.successBg
                                  : kind === "error" ? T.dangerBg
                                  : kind === "warning" ? T.warningBg : T.infoBg

    width: 360
    height: Math.max(60, col.implicitHeight + 28)
    radius: 10
    color: T.surface
    border.width: 1
    border.color: T.border

    Rectangle {   // sombra
        z: -1
        anchors.fill: parent
        anchors.topMargin: 4
        anchors.bottomMargin: -4
        anchors.leftMargin: -1
        anchors.rightMargin: -1
        radius: 12
        color: "#1A0F172A"
    }

    opacity: 0
    transform: Translate { id: slide; x: 24 }
    Component.onCompleted: enterAnim.start()
    Timer { interval: root.timeout; running: !hover.hovered; onTriggered: root.closed() }
    HoverHandler { id: hover }

    ParallelAnimation {
        id: enterAnim
        NumberAnimation { target: root; property: "opacity"; to: 1; duration: Theme.animBase }
        NumberAnimation { target: slide; property: "x"; to: 0; duration: Theme.animSlow
                          easing.type: Easing.OutCubic }
    }

    RowLayout {
        id: col
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
        spacing: 12

        Rectangle {
            Layout.preferredWidth: 32
            Layout.preferredHeight: 32
            Layout.alignment: Qt.AlignTop
            radius: 16
            color: root.toneBg
            Icon {
                anchors.centerIn: parent
                size: Theme.iconAction
                color: root.tone
                name: root.kind === "success" ? "circle-check"
                    : root.kind === "error" ? "circle-x"
                    : root.kind === "warning" ? "triangle-alert" : "info"
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Text {
                text: root.toastTitle
                font.pixelSize: Theme.fontBody
                font.weight: Font.DemiBold
                color: T.text
                Layout.fillWidth: true
                elide: Text.ElideRight
            }
            Text {
                visible: root.toastMessage.length > 0
                text: root.toastMessage
                font.pixelSize: Theme.fontSmall
                color: T.textSec
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                maximumLineCount: 4
                elide: Text.ElideRight
            }
        }
        IconButton {
            Layout.alignment: Qt.AlignTop
            width: 24; height: 24
            iconName: "x"
            iconSize: 14
            tip: "Cerrar"
            onClicked: root.closed()
        }
    }
}
