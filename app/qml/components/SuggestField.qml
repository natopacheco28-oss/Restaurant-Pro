import QtQuick
import QtQuick.Controls as C

/* Campo con sugerencias filtradas mientras escribes (clientes registrados,
   productos del catálogo). Coincidencias por subcadena (nombre/teléfono/
   categoría); si no hay coincidencia el texto libre se queda tal cual —
   el alta automática la hace quien usa el campo. */
Item {
    id: root
    property var rows: []            // [{id, label, text, search, ...}]
    property string placeholderText: ""
    property int pickedId: 0         // id del elemento elegido (0 = texto libre)
    property var pickedRow: null     // fila completa elegida
    readonly property alias text: field.text
    property int maxVisible: 8
    signal picked(var row)

    implicitHeight: field.implicitHeight

    function clear() {
        field.text = ""
        pickedId = 0
        pickedRow = null
        sug.close()
    }

    function forceFocus() {
        field.forceActiveFocus()
    }

    function pick(row) {
        _picking = true
        pickedId = Number(row.id || 0)
        pickedRow = row
        field.text = String(row.text !== undefined && row.text !== null
                            ? row.text : row.label)
        _picking = false
        sug.close()
        root.picked(row)
    }

    function _matches(term) {
        var out = []
        term = String(term || "").trim().toLowerCase()
        for (var i = 0; i < rows.length && out.length < maxVisible; i++) {
            var hay = (String(rows[i].label || "") + " "
                       + String(rows[i].search || "")).toLowerCase()
            if (!term || hay.indexOf(term) >= 0)
                out.push({ idx: i, id: rows[i].id, label: String(rows[i].label || "") })
        }
        return out
    }

    property bool _picking: false

    C.TextField {
        id: field
        anchors {
            left: parent.left; right: parent.right
            verticalCenter: parent.verticalCenter
        }
        selectByMouse: true
        font.pixelSize: 13
        color: enabled ? T.text : T.disabledText
        placeholderText: root.placeholderText
        background: Rectangle {
            radius: 6
            color: field.enabled ? T.fieldBg : T.disabledBg
            border.width: field.activeFocus ? 2 : 1
            border.color: field.activeFocus ? T.accent : T.border
            Behavior on border.color { ColorAnimation { duration: 120 } }
        }
        onTextChanged: {
            if (_picking)
                return
            pickedId = 0
            pickedRow = null
            sugModel.clear()
            var m = _matches(text)
            for (var i = 0; i < m.length; i++)
                sugModel.append(m[i])
            if (text.length > 0 && m.length > 0)
                sug.open()
            else
                sug.close()
        }
        onActiveFocusChanged: {
            if (activeFocus && text.length > 0 && sugModel.count > 0)
                sug.open()
        }
        onAccepted: {
            // Enter con una sola coincidencia → elige; con el campo limpio
            // queda el texto libre para el alta automática.
            if (sugModel.count === 1)
                root.pick(root.rows[sugModel.get(0).idx])
        }
    }

    C.Popup {
        id: sug
        y: field.height + 4
        width: root.width
        padding: 4
        closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutside
        background: Rectangle {
            color: T.surface
            radius: 8
            border.color: T.border
            border.width: 1
        }
        contentItem: ListView {
            id: sugList
            clip: true
            implicitHeight: Math.min(contentHeight, 8 * 34)
            interactive: contentHeight > 8 * 34
            model: ListModel { id: sugModel }
            spacing: 2
            delegate: C.ItemDelegate {
                id: sugDel
                required property var model
                required property int index
                width: sugList.width
                height: 32
                contentItem: Text {
                    leftPadding: 8
                    text: sugDel.model.label
                    font.pixelSize: 13
                    color: T.text
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
                background: Rectangle {
                    radius: 5
                    color: sugDel.index === sugList.currentIndex
                           ? Qt.rgba(0.145, 0.388, 0.921, 0.12) : "transparent"
                }
                onClicked: root.pick(root.rows[sugDel.model.idx])
            }
        }
    }
}
