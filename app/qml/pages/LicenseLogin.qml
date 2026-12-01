import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import "../components"
/* Inicio de sesión LOCAL (sin internet) del Restaurante Pro.
   Ventana previa a la interfaz: verifica las credenciales de esta PC
   (del negocio, o del desarrollador si el software se movió/recién se
   entrega). La licencia está vinculada al hardware (HWID).

   «Recordar usuario y clave»: la casilla aparece al escribir usuario y
   clave. Si se marca, al abrir de nuevo el programa el usuario ya está
   puesto y basta con pulsar «Entrar». La clave nunca se guarda (se guarda
   un token firmado que deja de valer si cambia la clave o la PC). */
C.ApplicationWindow {
    id: loginWindow
    width: 420
    height: 540
    visible: true
    title: "Restaurante Pro — Inicio de sesión"
    color: "#16213E"

    signal loginAccepted()

    readonly property color accent: "#3B82F6"
    // true mientras se muestra el usuario recordado sin tocar los campos
    property bool rememberedMode: false
    property string rememberedUser: ""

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
                onTextEdited: if (loginWindow.rememberedMode && text !== loginWindow.rememberedUser)
                                  loginWindow.rememberedMode = false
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
                placeholderText: loginWindow.rememberedMode ? "Clave recordada: solo pulsa Entrar"
                                                            : "••••••"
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
                onTextEdited: if (text.length > 0) loginWindow.rememberedMode = false
            }
        }

        // Casilla «Recordar»: aparece al escribir usuario y clave (o si ya
        // hay un usuario recordado, para poder desmarcarla y olvidarlo).
        Item {
            id: rememberRow
            objectName: "rememberRow"
            Layout.fillWidth: true
            Layout.preferredHeight: 24
            visible: loginWindow.rememberedMode ||
                     (userInput.text.trim().length > 0 && passInput.text.length > 0)

            Row {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8

                Rectangle {
                    id: rememberBox
                    objectName: "rememberBox"
                    property bool checked: false
                    width: 18
                    height: 18
                    radius: 4
                    anchors.verticalCenter: parent.verticalCenter
                    color: checked ? loginWindow.accent : "#1E2A4A"
                    border.width: 1
                    border.color: checked ? loginWindow.accent : "#4A5A7E"
                    Icon {
                        anchors.centerIn: parent
                        name: "check"
                        size: 14
                        color: "#FFFFFF"
                        visible: rememberBox.checked
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Recordar usuario y clave en esta PC"
                    font.pixelSize: 13
                    color: "#D5DDEE"
                }
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: rememberBox.checked = !rememberBox.checked
            }
            Accessible.role: Accessible.CheckBox
            Accessible.name: "Recordar usuario y clave en esta PC"
        }

        Text {
            id: rememberedHint
            objectName: "rememberedHint"
            Layout.fillWidth: true
            visible: loginWindow.rememberedMode
            text: rememberBox.checked
                  ? "Usuario recordado en esta PC. Pulsa Entrar."
                  : "Al entrar, esta PC dejará de recordar al usuario."
            font.pixelSize: 11
            color: "#93A3C4"
            wrapMode: Text.WordWrap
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
        var r
        if (loginWindow.rememberedMode && passInput.text.length === 0)
            r = License.login_remembered(rememberBox.checked)
        else
            r = License.login_with(userInput.text.trim(), passInput.text, rememberBox.checked)
        if (r.ok) {
            if ((r.remember_notice || "").length > 0) {
                // p. ej. el usuario maestro no se recuerda: avisar y seguir
                errorLabel.color = "#FBBF24"
                errorLabel.text = r.remember_notice
                enterBtn.enabled = false
                closeTimer.start()
                return
            }
            loginWindow._accept()
        } else {
            errorLabel.color = "#F87171"
            errorLabel.text = r.message || "Acceso denegado."
            if (loginWindow.rememberedMode) {
                // el recuerdo ya no vale (cambió la clave): pedirla
                loginWindow.rememberedMode = false
                rememberBox.checked = false
            }
            passInput.selectAll()
            passInput.forceActiveFocus()
        }
    }

    function _accept() {
        errorLabel.text = ""
        loginWindow.loginAccepted()
        loginWindow.close()
    }

    Timer {
        id: closeTimer
        interval: 2200
        onTriggered: loginWindow._accept()
    }

    Component.onCompleted: {
        var rem = License.remembered()
        if (rem.active) {
            loginWindow.rememberedUser = rem.username
            userInput.text = rem.username
            rememberBox.checked = true
            loginWindow.rememberedMode = true
            passInput.forceActiveFocus()
        } else {
            userInput.forceActiveFocus()
        }
    }

    onClosing: if (!License.logged) Qt.quit()
}
