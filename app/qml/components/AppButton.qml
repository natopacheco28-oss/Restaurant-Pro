import QtQuick
import QtQuick.Controls as C
import Theme

/*
 * Botón base del sistema de diseño.
 *   variant: primary | secondary | outline | ghost | danger
 *            (alias heredados: "subtle" → secondary)
 *   size:    small (32) | standard (38) | primary (42) | large (46)
 *   iconName: icono Lucide opcional (16 px; 18 px en tamaños grandes)
 *   loading:  muestra un indicador y bloquea los clics
 * Estados: normal, hover, presionado, deshabilitado, cargando y foco.
 */
C.Button {
    id: control

    property string variant: "primary"
    property string size: "standard"
    property string iconName: ""
    property bool loading: false
    // Compatibilidad: texto de icono antiguo (se ignora; usar iconName)
    property string iconText: ""

    readonly property string kind: variant === "subtle" ? "secondary" : variant
    readonly property bool filled: kind === "primary" || kind === "danger"
    readonly property int iconPx: size === "primary" || size === "large"
                                  ? Theme.iconAction : Theme.iconButton

    implicitHeight: size === "small" ? Theme.buttonSmall
                  : size === "primary" ? Theme.buttonPrimary
                  : size === "large" ? Theme.buttonLarge : Theme.buttonHeight
    implicitWidth: Math.max(implicitHeight,
                            contentRow.implicitWidth + 2 * horizontalPadding)
    horizontalPadding: size === "small" ? 12 : (size === "large" ? 18 : Theme.buttonPaddingH)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    font.pixelSize: size === "small" ? Theme.fontBody : Theme.fontNormal
    font.weight: Font.DemiBold

    readonly property color fgColor: {
        if (!control.enabled && !control.loading) return T.disabledText
        if (control.filled) return T.white
        if (control.kind === "outline") return T.accent
        return T.text
    }

    background: Rectangle {
        radius: Theme.buttonRadius
        color: {
            if (!control.enabled && !control.loading)
                return control.kind === "ghost" ? "transparent" : T.disabledBg
            var k = control.kind
            if (control.pressed) {
                if (k === "primary") return T.accentPressed
                if (k === "danger") return Qt.darker(T.danger, 1.18)
                if (k === "outline") return Qt.rgba(0.145, 0.388, 0.921, 0.14)
                return T.pressed
            }
            if (control.hovered) {
                if (k === "primary") return T.accentHover
                if (k === "danger") return Qt.darker(T.danger, 1.08)
                if (k === "outline") return T.selected
                return T.hover
            }
            if (k === "primary") return T.accent
            if (k === "danger") return T.danger
            if (k === "secondary") return T.surface
            return "transparent"
        }
        border.width: control.kind === "secondary" || control.kind === "outline" ? 1 : 0
        border.color: control.kind === "outline"
                      ? (control.enabled ? T.accent : T.border)
                      : (control.hovered ? T.borderStrong : T.border)
        Behavior on color { ColorAnimation { duration: Theme.animFast } }

        // Anillo de foco (teclado) — accesibilidad
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: Theme.buttonRadius + 3
            color: "transparent"
            border.width: 2
            border.color: Qt.rgba(0.231, 0.51, 0.965, 0.45)
            visible: control.visualFocus
        }
    }

    contentItem: Item {
        implicitWidth: contentRow.implicitWidth
        implicitHeight: contentRow.implicitHeight
        Row {
            id: contentRow
            anchors.centerIn: parent
            spacing: 8
            Icon {
                id: leadIcon
                visible: control.iconName.length > 0 || control.loading
                anchors.verticalCenter: parent.verticalCenter
                name: control.loading ? "loader-circle" : control.iconName
                size: control.iconPx
                color: control.fgColor
                RotationAnimator on rotation {
                    running: control.loading
                    loops: Animation.Infinite
                    from: 0; to: 360; duration: 900
                }
                onVisibleChanged: if (!control.loading) rotation = 0
            }
            Text {
                visible: control.text.length > 0
                anchors.verticalCenter: parent.verticalCenter
                text: control.text
                font: control.font
                color: control.fgColor
                elide: Text.ElideRight
            }
        }
    }

    // Mientras carga no responde a clics (sin parecer deshabilitado)
    MouseArea {
        anchors.fill: parent
        visible: control.loading
        cursorShape: Qt.BusyCursor
        acceptedButtons: Qt.AllButtons
    }
    HoverHandler { cursorShape: control.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor }
}
