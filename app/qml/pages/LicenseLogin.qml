import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
/* Inicio de sesión LOCAL (sin internet) del Restaurante Pro.
   Ventana previa a la interfaz: verifica las credenciales de esta PC
   (del negocio, o del desarrollador si el software se movió/recién se
   entrega). La licencia está vinculada al hardware (HWID). */
C.ApplicationWindow {
    id: loginWindow
    width: 420
    height: 500
    visible: true
    title: "Restaurante Pro — Inicio de sesión"
    color: "#16213E"

    signal loginAccepted()

    readonly property color accent: "#3B82F6"

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 32
        spacing: 12

        Item { Layout.fillHeight: true; Layout.preferredHeight: 12 }

        Image {
            source: Bridge.logoUrl
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 120
            Layout.preferredHeight: 90
            fillMode: Image.PreserveAspectFit
            mipmap: true
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "Restaurante Pro"
            font.pixelSize: 22
            font.weight: Font.Bold
            color: "#FFFFFF"
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "Software administrador de restaurantes · PC principal"
            font.pixelSize: 12
            color: "#93A3C4"
        }

        Item { Layout.preferredHeight: 10 }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Usuario"; font.pixelSize: 12; color: "#B9C4DD" }
            C.TextField {
                id: userInput
                objectName: "userInput"
                Layout.fillWidth: true
                height: 38
                placeholderText: "Usuario de esta PC"
                font.pixelSize: 14
                color: "#FFFFFF"
                placeholderTextColor: "#6B7A99"
                background: Rectangle {
                    radius: 7
                    color: "#1E2A4A"
                    border.width: userInput.activeFocus ? 2 : 1
                    border.color: userInput.activeFocus ? loginWindow.accent : "#33415E"
                }
                onAccepted: loginWindow._try()
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Clave"; font.pixelSize: 12; color: "#B9C4DD" }
            C.TextField {
                id: passInput
                objectName: "passInput"
                Layout.fillWidth: true
                height: 38
                echoMode: TextInput.Password
                placeholderText: "••••••"
                font.pixelSize: 14
                color: "#FFFFFF"
                placeholderTextColor: "#6B7A99"
                background: Rectangle {
                    radius: 7
                    color: "#1E2A4A"
                    border.width: passInput.activeFocus ? 2 : 1
                    border.color: passInput.activeFocus ? loginWindow.accent : "#33415E"
                }
                onAccepted: loginWindow._try()
            }
        }

        Text {
            id: errorLabel
            objectName: "errorLabel"
            Layout.fillWidth: true
            visible: text.length > 0
            text: ""
            font.pixelSize: 12
            color: "#F87171"
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
        }

        C.Button {
            id: enterBtn
            objectName: "enterBtn"
            text: "Entrar"
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 220
            Layout.preferredHeight: 40
            contentItem: Text {
                text: enterBtn.text
                font: enterBtn.font
                color: "#FFFFFF"
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            background: Rectangle {
                radius: 8
                color: enterBtn.hovered ? Qt.lighter(loginWindow.accent, 1.15)
                                        : loginWindow.accent
            }
            onClicked: loginWindow._try()
        }

        Text {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: "Licencia local vinculada a esta PC · HWID " +
                  (License.license_info().hwid || "—")
            font.pixelSize: 10
            color: "#5B6C8F"
        }

        Item { Layout.fillHeight: true }
    }

    function _try() {
        var r = License.login(userInput.text.trim(), passInput.text)
        if (r.ok) {
            errorLabel.text = ""
            loginWindow.loginAccepted()
            loginWindow.close()
        } else {
            errorLabel.text = r.message || "Acceso denegado."
            passInput.selectAll()
            passInput.forceActiveFocus()
        }
    }

    Component.onCompleted: userInput.forceActiveFocus()

    onClosing: if (!License.logged) Qt.quit()
}
