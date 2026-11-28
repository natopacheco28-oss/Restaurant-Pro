import QtQuick
import QtQuick.Controls as C

/*
 * Botón de la aplicación: variante primary (azul corporativo), ghost,
 * danger y subtle. Estados hover/pressed/disabled con transiciones suaves.
 */
C.Button {
    id: control

    property string variant: "primary"   // primary | ghost | danger | subtle
    property string iconText: ""

    implicitHeight: 34
    implicitWidth: contentRow.implicitWidth + 28
    hoverEnabled: true

    background: Rectangle {
        radius: 6
        color: {
            if (!control.enabled)
                return T.disabledBg
            if (control.pressed)
                return control.variant === "primary" ? T.accentPressed
                     : control.variant === "danger" ? Qt.darker(T.danger, 1.15)
                     : T.border
            if (control.hovered)
                return control.variant === "primary" ? T.accentHover
                     : control.variant === "danger" ? Qt.darker(T.danger, 1.08)
                     : T.border
            if (control.variant === "primary")
                return T.accent
            if (control.variant === "danger")
                return T.danger
            return "transparent"
        }
        border.width: control.variant === "ghost" || control.variant === "subtle" ? 1 : 0
        border.color: control.enabled ? T.border : T.disabledBg
        Behavior on color { ColorAnimation { duration: 120 } }
    }

    contentItem: Row {
        id: contentRow
        spacing: 6
        leftPadding: 6

        Text {
            visible: control.iconText.length > 0
            text: control.iconText
            font.pixelSize: 13
            anchors.verticalCenter: parent.verticalCenter
            color: control.variant === "primary" || control.variant === "danger"
                   ? "#FFFFFF" : (control.enabled ? T.text : T.disabledText)
        }
        Text {
            text: control.text
            font.pixelSize: 13
            font.weight: control.variant === "primary" || control.variant === "danger"
                         ? Font.DemiBold : Font.Normal
            anchors.verticalCenter: parent.verticalCenter
            color: control.variant === "primary" || control.variant === "danger"
                   ? "#FFFFFF" : (control.enabled ? T.text : T.disabledText)
        }
    }
}
