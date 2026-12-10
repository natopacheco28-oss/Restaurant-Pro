import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property var categories: []

    function reload() {
        categories = Pastas.categories()
    }

    Component.onCompleted: reload()
    Connections {
        target: Pastas
        function onDataChanged() { page.reload() }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 14

        SectionHeader {
            Layout.fillWidth: true
            title: "Pastas"
            subtitle: "Insumos disponibles al armar una pasta (solo lectura)."
            AppButton {
                variant: "secondary"
                iconName: "refresh-cw"
                text: "Actualizar"
                onClicked: page.reload()
            }
        }

        C.ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth

            ColumnLayout {
                width: parent.width
                spacing: 12

                Repeater {
                    model: page.categories
                    delegate: Rectangle {
                        id: catCard
                        required property var modelData
                        Layout.fillWidth: true
                        radius: 12
                        color: T.surface
                        border.width: 1
                        border.color: T.border
                        Layout.preferredHeight: catContent.implicitHeight + 20
                        implicitHeight: catContent.implicitHeight + 20

                        ColumnLayout {
                            id: catContent
                            anchors.fill: parent
                            anchors.margins: 12
                            spacing: 8

                            Text {
                                text: catCard.modelData.name
                                font.pixelSize: Theme.fontSubtitle
                                font.weight: Font.DemiBold
                                color: T.text
                            }

                            Flow {
                                Layout.fillWidth: true
                                spacing: 6
                                Repeater {
                                    model: catCard.modelData.options || []
                                    delegate: Rectangle {
                                        required property var modelData
                                        height: 26
                                        width: chipText.implicitWidth + 16
                                        radius: 13
                                        color: T.subtle
                                        border.width: 1
                                        border.color: T.border
                                        Text {
                                            id: chipText
                                            anchors.centerIn: parent
                                            text: modelData.name
                                            font.pixelSize: Theme.fontSmall
                                            color: T.text
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
