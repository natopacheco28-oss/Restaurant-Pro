import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import QtQuick.Dialogs
import Theme
import "../components"

/*
 * Copias de seguridad: crear respaldo, restaurar (de la lista o de un
 * archivo), eliminar, carpeta configurable y respaldo automático al cerrar.
 * Antes de restaurar SIEMPRE se guarda una copia de la base actual.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    readonly property var info: SettingsCtl.backupInfo

    Component.onCompleted: SettingsCtl.refresh_backups()

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.sectionGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Copias de seguridad"
            subtitle: "Protege la base de datos del restaurante (ventas, menú, inventario y clientes)"
            SecondaryButton {
                iconName: "folder-open"
                text: "Restaurar desde archivo…"
                onClicked: window.requireUnlock("restaurarArchivo")
            }
            PrimaryButton {
                iconName: "database-backup"
                text: "Crear respaldo ahora"
                onClicked: {
                    var r = SettingsCtl.backup_now()
                    Bridge.notify("Copias de seguridad", r.message || "", r.ok ? "success" : "error")
                }
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.availableWidth >= 900 ? 3 : 1
            columnSpacing: Theme.cardGap
            rowSpacing: Theme.cardGap
            StatCard {
                Layout.fillWidth: true
                title: "Último respaldo"
                value: page.info.last ? String(page.info.last).substring(0, 10) : "Nunca"
                iconName: "history"
                kind: page.info.last ? "success" : "warning"
                detail: page.info.last ? "a las " + String(page.info.last).substring(11) : "Crea tu primer respaldo"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Respaldos guardados"
                value: (page.info.count || 0) + " / " + (page.info.keep || 10)
                iconName: "archive"; kind: "accent"
                detail: "Se conservan los " + (page.info.keep || 10) + " más recientes"
            }
            StatCard {
                Layout.fillWidth: true
                title: "Espacio ocupado"
                value: Number(page.info.total_mb || 0).toLocaleString(Qt.locale(), "f", 1) + " MB"
                iconName: "hard-drive"; kind: "accent"
                detail: "En la carpeta de respaldos"
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Theme.cardGap

            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true
                title: "Respaldos disponibles"
                subtitle: "Del más reciente al más antiguo"
                DataTable {
                    anchors.fill: parent
                    model: SettingsCtl.backups
                    emptyIcon: "database"
                    emptyTitle: "Aún no hay respaldos"
                    emptyDetail: "Usa «Crear respaldo ahora» o activa el respaldo automático al cerrar."
                    columns: [
                        { title: "Fecha", role: "date", w: 1.4 },
                        { title: "Tipo", role: "kind", w: 1.4, type: "badge", align: "center",
                          badges: { "Manual": ["Manual", "info"], "Automático": ["Automático", "success"],
                                    "Antes de restaurar": ["Antes de restaurar", "warning"] } },
                        { title: "Archivo", role: "name", w: 2.6, hideBelow: 900 },
                        { title: "Tamaño", role: "size_kb", w: 1, align: "right", fmt: "qty" },
                        { title: "", role: "path", px: 92, type: "actions",
                          acts: ["restore", "delete"] }
                    ]
                    onActionClicked: function (index, act) {
                        var row = SettingsCtl.backups.rows[index]
                        if (!Security.unlocked) {
                            window.requireUnlock(act === "restore" ? "restaurar:" + index : "")
                            return
                        }
                        if (act === "restore") restoreDialog.openFor(row.date, row.path)
                        else deleteDialog.openFor(row.date, row.path)
                    }
                }
            }

            Card {
                Layout.preferredWidth: page.availableWidth >= 1000 ? 360 : 300
                Layout.fillHeight: true
                title: "Configuración"
                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    spacing: Theme.formRowGap

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Text { text: "Respaldo automático al cerrar"; font.pixelSize: Theme.fontBody; font.weight: Font.Medium; color: T.text }
                            Text {
                                Layout.fillWidth: true
                                text: "Guarda una copia cada vez que se cierra el programa."
                                font.pixelSize: Theme.fontSmall; color: T.textSec; wrapMode: Text.WordWrap
                            }
                        }
                        Toggle {
                            id: autoSw
                            Component.onCompleted: checked = SettingsCtl.get("backup.auto_on_close") !== false
                            onToggled: SettingsCtl.set("backup.auto_on_close", checked)
                        }
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: T.border }
                    FormField {
                        label: "Carpeta de respaldos"
                        helper: "Usa una memoria USB o carpeta sincronizada para mayor seguridad"
                        Field { readOnly: true; text: page.info.folder || ""; iconName: "folder" }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        AppButton {
                            Layout.fillWidth: true
                            variant: "secondary"; size: "small"
                            iconName: "folder-pen"; text: "Cambiar"
                            onClicked: window.requireUnlock("carpetaRespaldos")
                        }
                        AppButton {
                            Layout.fillWidth: true
                            variant: "secondary"; size: "small"
                            iconName: "external-link"; text: "Abrir"
                            onClicked: SettingsCtl.open_backup_dir()
                        }
                    }
                    AppButton {
                        Layout.fillWidth: true
                        visible: page.info.folder !== undefined && String(SettingsCtl.get("paths.backup_dir") || "") !== ""
                        variant: "ghost"; size: "small"
                        iconName: "rotate-ccw"; text: "Usar carpeta predeterminada"
                        onClicked: {
                            var r = SettingsCtl.set_backup_dir("")
                            Bridge.notify("Copias de seguridad", r.message || "", r.ok ? "success" : "error")
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: tip.implicitHeight + 20
                        radius: Theme.buttonRadius
                        color: T.warningBg
                        border.width: 1
                        border.color: "#FDE68A"
                        RowLayout {
                            id: tip
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 10
                            Icon { name: "triangle-alert"; size: Theme.iconButton; color: T.warningText; Layout.alignment: Qt.AlignTop }
                            Text {
                                Layout.fillWidth: true
                                text: "Restaurar reemplaza TODOS los datos actuales. Antes se crea una copia automática "
                                    + "«Antes de restaurar». Reinicia el programa al terminar."
                                font.pixelSize: Theme.fontSmall
                                color: T.text
                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
            }
        }
    }

    ConfirmDialog {
        id: restoreDialog
        property string targetPath: ""
        heading: "Restaurar respaldo"
        confirmText: "Restaurar"
        destructive: true
        function openFor(label, path) {
            targetPath = path
            message = "¿Restaurar el respaldo del " + label + "? Los datos actuales se reemplazarán "
                    + "(antes se guarda una copia automática). Reinicia el programa al terminar."
            open()
        }
        onConfirmed: {
            var r = SettingsCtl.restore_backup(targetPath)
            Bridge.notify("Copias de seguridad", r.message || "", r.ok ? "success" : "error")
        }
    }
    ConfirmDialog {
        id: deleteDialog
        property string targetPath: ""
        heading: "Eliminar respaldo"
        confirmText: "Eliminar"
        destructive: true
        function openFor(label, path) {
            targetPath = path
            message = "¿Eliminar el respaldo del " + label + "? Esta acción no se puede deshacer."
            open()
        }
        onConfirmed: {
            var r = SettingsCtl.delete_backup(targetPath)
            Bridge.notify("Copias de seguridad", r.message || "", r.ok ? "success" : "error")
        }
    }
    FileDialog {
        id: restoreFileDialog
        title: "Elegir respaldo a restaurar"
        nameFilters: ["Base de datos (*.db)"]
        onAccepted: restoreDialog.openFor("archivo «" + selectedFile.toString().split("/").pop() + "»",
                                          selectedFile.toString())
    }
    FolderDialog {
        id: folderDialog
        title: "Carpeta de respaldos"
        onAccepted: {
            var r = SettingsCtl.set_backup_dir(selectedFolder.toString())
            Bridge.notify("Copias de seguridad", r.message || "", r.ok ? "success" : "error")
        }
    }

    Connections {
        target: window
        function onUnlockCompleted(action) {
            if (action === "restaurarArchivo") restoreFileDialog.open()
            else if (action === "carpetaRespaldos") folderDialog.open()
            else if (String(action).indexOf("restaurar:") === 0) {
                var row = SettingsCtl.backups.rows[Number(String(action).split(":")[1])]
                if (row) restoreDialog.openFor(row.date, row.path)
            }
        }
    }
}
