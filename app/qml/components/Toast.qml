import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

/* Notificación moderna con auto-cierre (éxito / error / aviso / info). */
Rectangle {
    id: root
    property string toastTitle: ""
    property string toastMessage: ""
    property string kind: "info"          // success | error | warning | info
    signal closed()

    width: 380
    height: Math.max(56, col.implicitHeight + 20)
    radius: 10
    color: T.surface
    border.width: 1
    border.color: kind === "success" ? T.success
               : kind === "error" ? T.danger
               : kind === "warning" ? T.warning : T.border

    opacity: 0
    Component.onCompleted: enterAnim.start()
    Timer { interval: 4200; running: true; onTriggered: root.closed() }

    SequentialAnimation {
        id: enterAnim
        NumberAnimation { target: root; property: "opacity"; to: 1; duration: 160 }
    }

    RowLayout {
        id: col
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        spacing: 10

        Rectangle {
            Layout.preferredWidth: 34
            Layout.preferredHeight: 34
            radius: 8
            color: root.kind === "success" ? T.success
                 : root.kind === "error" ? T.danger
                 : root.kind === "warning" ? T.warning : T.accent
            Text {
                anchors.centerIn: parent
                font.pixelSize: 15
                font.weight: Font.Bold
                text: root.kind === "success" ? "✓"
                    : root.kind === "error" ? "!"
                    : root.kind === "warning" ? "⚠" : "i"
                color: "#FFFFFF"
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Text {
                text: root.toastTitle
                font.pixelSize: 13; font.weight: Font.DemiBold; color: T.text
                Layout.fillWidth: true
                elide: Text.ElideRight
            }
            Text {
                visible: root.toastMessage.length > 0
                text: root.toastMessage
                font.pixelSize: 12; color: T.textSec
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
            }
        }
        Item {
            width: 26; height: 26
            Layout.alignment: Qt.AlignTop
            Text { anchors.centerIn: parent; text: "✕"; font.pixelSize: 11; color: T.textSec }
            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.closed()
            }
        }
    }
}
