import QtQuick
import QtQuick.Controls as C
import Theme

/*
 * Lista desplegable (40 px, radio 8) — modelo {label, value} o lista simple.
 *   compact: 36 px (filtros) · iconName: icono Lucide a la izquierda
 */
C.ComboBox {
    id: control
    property string label: ""
    property string placeholderText: ""
    property bool compact: false
    property string iconName: ""
    implicitHeight: compact ? Theme.searchHeight : Theme.fieldHeight
    implicitWidth: 180
    font.pixelSize: Theme.fontBody
    hoverEnabled: true

    displayText: currentIndex < 0 && placeholderText.length > 0
                 ? placeholderText : C.ComboBox.displayText

    background: Rectangle {
        radius: Theme.fieldRadius
        color: control.enabled ? T.fieldBg : T.disabledBg
        border.width: 1
        border.color: control.activeFocus || control.popup.visible ? T.accent
                    : control.hovered ? T.borderStrong : T.border
        Behavior on border.color { ColorAnimation { duration: Theme.animFast } }
        Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: Theme.fieldRadius + 3
            color: "transparent"
            border.width: 3
            border.color: Qt.rgba(0.145, 0.388, 0.921, 0.15)
            visible: control.visualFocus || control.popup.visible
        }
        Icon {
            visible: control.iconName.length > 0
            name: control.iconName
            size: Theme.iconButton
            color: T.textMuted
            anchors { left: parent.left; leftMargin: Theme.fieldPaddingH
                      verticalCenter: parent.verticalCenter }
        }
    }
    contentItem: Text {
        leftPadding: control.iconName.length > 0
                     ? Theme.fieldPaddingH + Theme.iconButton + 8 : Theme.fieldPaddingH
        rightPadding: 34
        text: control.displayText
        font.pixelSize: Theme.fontBody
        color: control.enabled ? (control.currentIndex < 0 ? T.textMuted : T.text)
                               : T.disabledText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: Icon {
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        name: "chevron-down"
        size: Theme.iconButton
        color: T.textSec
        rotation: control.popup.visible ? 180 : 0
        Behavior on rotation { NumberAnimation { duration: Theme.animFast } }
    }
    popup: C.Popup {
        y: control.height + 4
        width: Math.max(control.width, 220)
        implicitHeight: Math.min(contentItem.implicitHeight + 12, 360)
        padding: 6
        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.animFast }
            NumberAnimation { property: "y"; from: control.height; to: control.height + 4
                              duration: Theme.animFast; easing.type: Easing.OutCubic }
        }
        exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 90 } }
        background: Rectangle {
            color: T.surface; radius: 10; border.color: T.border; border.width: 1
            Rectangle {   // sombra suave
                z: -1
                anchors.fill: parent
                anchors.topMargin: 4
                anchors.margins: -1
                radius: 11
                color: T.shadow
            }
        }
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.delegateModel
            currentIndex: control.highlightedIndex
            spacing: 2
            delegate: C.ItemDelegate {
                id: itemDel
                // Con modelos de base de datos (QAbstractListModel) `modelData`
                // NO existe: la lista salía VACÍA y no se podía elegir nada.
                // Se resuelve con textRole y respaldo a label/name.
                required property var model
                required property int index
                readonly property string displayLabel: {
                    if (control.textRole.length > 0) {
                        var v = itemDel.model[control.textRole]
                        if (v !== undefined && v !== null) return String(v)
                    }
                    // IMPORTANTE: con `required property …` Qt NO inyecta
                    // los context properties — referir `modelData` sin más
                    // lanza ReferenceError y ABORTA este binding (lista
                    // vacía). Se consulta con typeof (seguro).
                    if (typeof modelData !== "undefined"
                            && modelData !== null) {
                        if (typeof modelData === "object"
                                && modelData.label !== undefined)
                            return String(modelData.label)
                        return String(modelData)
                    }
                    // Arreglos de JS: el ítem llega envuelto como
                    // {modelData: …} — con `required property var model`
                    // el context property `modelData` NO existe, y sin
                    // esto la lista se ve VACÍA (roles, filtros, etc.).
                    var wrapped = itemDel.model
                            ? itemDel.model.modelData : undefined
                    if (wrapped !== undefined && wrapped !== null) {
                        if (typeof wrapped === "object"
                                && wrapped.label !== undefined)
                            return String(wrapped.label)
                        return String(wrapped)
                    }
                    if (itemDel.model.label !== undefined)
                        return String(itemDel.model.label)
                    if (itemDel.model.name !== undefined)
                        return String(itemDel.model.name)
                    // último recurso: el modelo ES el texto plano
                    if (itemDel.model !== undefined && itemDel.model !== null
                            && typeof itemDel.model !== "object")
                        return String(itemDel.model)
                    return ""
                }
                width: ListView.view ? ListView.view.width : control.width
                height: 36
                contentItem: Text {
                    leftPadding: 4
                    text: itemDel.displayLabel
                    font.pixelSize: Theme.fontBody
                    font.weight: control.currentIndex === itemDel.index ? Font.DemiBold : Font.Normal
                    color: control.currentIndex === itemDel.index ? T.accent : T.text
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
                highlighted: control.highlightedIndex === itemDel.index
                background: Rectangle {
                    radius: 6
                    color: itemDel.highlighted ? T.hover
                         : control.currentIndex === itemDel.index ? T.selected : "transparent"
                }
            }
        }
    }

    Text {
        visible: control.label.length > 0
        text: control.label
        font.pixelSize: Theme.fontSmall
        font.weight: Font.Medium
        color: T.textSec
        anchors { left: parent.left; bottom: parent.top; bottomMargin: 4 }
    }
}
