import QtQuick

/* Insignia de estado con color semántico (punto + texto). */
Rectangle {
    id: root
    property string text: ""
    property string kind: "info"     // success | warning | danger | info

    radius: 10
    height: 22
    width: row.implicitWidth + 18
    color: {
        if (kind === "success") return Qt.rgba(0.086, 0.639, 0.29, 0.14)
        if (kind === "warning") return Qt.rgba(0.851, 0.469, 0.024, 0.16)
        if (kind === "danger")  return Qt.rgba(0.862, 0.145, 0.145, 0.14)
        return Qt.rgba(0.145, 0.388, 0.921, 0.12)
    }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Rectangle {
            width: 7; height: 7; radius: 3.5; anchors.verticalCenter: parent.verticalCenter
            color: root.kind === "success" ? "#16A34A"
                 : root.kind === "warning" ? "#D97706"
                 : root.kind === "danger" ? "#DC2626" : "#2563EB"
        }
        Text {
            text: root.text
            font.pixelSize: 11
            font.weight: Font.DemiBold
            color: T.text
            anchors.verticalCenter: parent.verticalCenter
        }
    }
}
