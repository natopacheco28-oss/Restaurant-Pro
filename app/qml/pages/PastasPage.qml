import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property int productId: 1

    PastaOrderDialog {
        id: pastaDlg
        onAddedToComanda: window.navigate("pos")
    }

    Component.onCompleted: pastaDlg.openFor(productId)

    ColumnLayout {
        anchors.fill: parent
        spacing: 14

        SectionHeader {
            Layout.fillWidth: true
            title: "Pastas"
            subtitle: "Configura tu pasta y agrégala al carrito."
            AppButton {
                variant: "primary"
                iconName: "utensils"
                text: "Armar pasta"
                onClicked: pastaDlg.openFor(page.productId)
            }
        }

        Text {
            Layout.fillWidth: true
            text: "Usa el configurador para elegir ingredientes, opcionales y agregar la pasta al carrito."
            color: T.textSec
            font.pixelSize: Theme.fontBody
            wrapMode: Text.WordWrap
        }
    }
}