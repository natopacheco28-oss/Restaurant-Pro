import QtQuick
import Theme

/* Insignia de estado (pastilla) con color semántico y punto indicador.
   kind: success | warning | danger | info | neutral */
Rectangle {
    id: root
    property string text: ""
    property string kind: "info"
    property bool dot: true

    radius: height / 2
    height: 22
    width: row.implicitWidth + 16
    implicitWidth: width
    implicitHeight: height
    color: kind === "success" ? T.successBg
         : kind === "warning" ? T.warningBg
         : kind === "danger" ? T.dangerBg
         : kind === "neutral" ? T.hover : T.infoBg
    border.width: 1
    border.color: kind === "success" ? "#BBF7D0"
                : kind === "warning" ? "#FDE68A"
                : kind === "danger" ? "#FECACA"
                : kind === "neutral" ? T.border : "#BFDBFE"

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Rectangle {
            visible: root.dot
            width: 6; height: 6; radius: 3
            anchors.verticalCenter: parent.verticalCenter
            color: root.kind === "success" ? T.success
                 : root.kind === "warning" ? T.warning
                 : root.kind === "danger" ? T.danger
                 : root.kind === "neutral" ? T.textMuted : T.accent
        }
        Text {
            text: root.text
            font.pixelSize: Theme.fontSmall
            font.weight: Font.Medium
            anchors.verticalCenter: parent.verticalCenter
            color: root.kind === "success" ? T.successText
                 : root.kind === "warning" ? T.warningText
                 : root.kind === "danger" ? T.dangerText
                 : root.kind === "neutral" ? T.navText : T.accent
        }
    }
}
