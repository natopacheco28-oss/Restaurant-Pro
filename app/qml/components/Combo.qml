import QtQuick
import QtQuick.Controls as C

/* ComboBox estilizado (modelo {label, value} o lista simple). */
C.ComboBox {
    id: control
    property string label: ""
    property string placeholderText: ""
    implicitHeight: 34
    font.pixelSize: 13

    displayText: currentIndex < 0 && placeholderText.length > 0
                 ? placeholderText : C.ComboBox.displayText

    background: Rectangle {
        radius: 6
        color: control.enabled ? T.fieldBg : T.disabledBg
        border.width: control.activeFocus ? 2 : 1
        border.color: control.activeFocus ? T.accent : T.border
    }
    contentItem: Text {
        leftPadding: 10; rightPadding: 30
        text: control.displayText
        font.pixelSize: 13
        color: control.enabled ? T.text : T.disabledText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: Text {
        anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
        text: "▾"; font.pixelSize: 13; color: T.textSec
    }
    popup: C.Popup {
        y: control.height + 4
        width: Math.max(control.width, 240)
        implicitHeight: Math.min(contentItem.implicitHeight + 16, 420)
        padding: 4
        background: Rectangle { color: T.surface; radius: 8; border.color: T.border; border.width: 1 }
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
                width: ListView.width
                height: 32
                contentItem: Text {
                    leftPadding: 8
                    text: itemDel.displayLabel
                    font.pixelSize: 13
                    color: itemDel.highlighted ? T.accent : T.text
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
                highlighted: control.highlightedIndex === itemDel.index
                background: Rectangle {
                    radius: 5
                    color: itemDel.highlighted ? Qt.rgba(0.145, 0.388, 0.921, 0.12) : "transparent"
                }
            }
        }
    }

    Text {
        visible: control.label.length > 0
        text: control.label
        font.pixelSize: 12
        color: T.textSec
        anchors { left: parent.left; bottom: parent.top; bottomMargin: 2 }
    }
}
