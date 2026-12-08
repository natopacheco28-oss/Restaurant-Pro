import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Modificadores (estilo Loyverse): grupos de opciones reutilizables que se
 * vinculan a productos — p. ej. «Arma tu pasta», que es UN grupo con
 * secciones (Tamaño / Pasta / Salsa / Proteína / Vegetales / Aderezo).
 *
 * Cada grupo define reglas generales (mínimo, máximo, obligatorio) que solo
 * aplican a las opciones SIN sección («regla general»). Cada sección tiene
 * sus propias reglas y sus opciones anidadas.
 *
 * Requiere el modo edición desbloqueado (candado del menú de usuario),
 * igual que el resto de las pantallas de administración.
 */
C.Page {
    id: page
    padding: Theme.pageMargin
    background: null

    property var groups: []
    property int selectedId: 0
    property var sectionChoices: ["Sin sección (regla general)"]
    property var sectionChoiceIds: [0]
    readonly property var selectedGroup: {
        for (var i = 0; i < groups.length; i++)
            if (groups[i].id === selectedId) return groups[i]
        return null
    }

    function findGroup(id) {
        for (var i = 0; i < groups.length; i++)
            if (groups[i].id === id) return groups[i]
        return null
    }

    function reload(keepId) {
        groups = Modifiers.groups()
        var target = (keepId === undefined) ? selectedId : keepId
        if (target && findGroup(target)) selectedId = target
        else selectedId = groups.length > 0 ? groups[0].id : 0
        loadEditor()
    }

    function refreshChoices() {
        var labels = ["Sin sección (regla general)"]
        var ids = [0]
        var secs = page.selectedGroup ? (page.selectedGroup.sections || []) : []
        for (var i = 0; i < secs.length; i++) {
            labels.push(secs[i].name)
            ids.push(secs[i].id)
        }
        page.sectionChoices = labels
        page.sectionChoiceIds = ids
    }

    function loadEditor() {
        var g = selectedGroup
        refreshChoices()
        if (!g) {
            optionsModel.clear(); productsModel.clear(); return
        }
        nameField.text = g.name
        minSpin.value = g.min_select
        maxSpin.value = g.max_select
        requiredCheck.checked = !!g.required
        activeCheck.checked = !!g.active
        optionsModel.clear()
        var opts = g.options || []
        for (var i = 0; i < opts.length; i++)
            optionsModel.append({ optId: opts[i].id, name: opts[i].name,
                                  price: Number(opts[i].price_delta),
                                  available: !!opts[i].available, sort: i })
        productsModel.clear()
        var prods = Modifiers.group_products(g.id)
        for (var j = 0; j < prods.length; j++)
            productsModel.append({ pid: prods[j].id, name: prods[j].name,
                                   linked: !!prods[j].linked })
        productSearch.text = ""
    }

    function lockedWarn() {
        Bridge.notify("Edición bloqueada",
                      "Desbloquea la edición desde el menú de usuario.", "warning")
    }

    function notify(r) {
        Bridge.notify(r.ok ? "Listo" : "Error", r.message || "",
                      r.ok ? "success" : "error")
    }

    // ── grupo ────────────────────────────────────────────────────────────
    function saveGroup() {
        if (!Security.unlocked) { page.lockedWarn(); return }
        if (!page.selectedGroup) return
        var r = Modifiers.save_group({
            id: page.selectedGroup.id,
            name: nameField.text,
            min_select: minSpin.value,
            max_select: maxSpin.value,
            required: requiredCheck.checked,
            active: activeCheck.checked,
            sort: page.selectedGroup.sort || 0
        })
        page.notify(r)
        if (r.ok) page.reload(page.selectedGroup.id)
    }

    function newGroup() {
        if (!Security.unlocked) { page.lockedWarn(); return }
        var r = Modifiers.save_group({
            id: 0, name: "Nuevo grupo",
            min_select: 0, max_select: 1, required: false,
            active: true, sort: page.groups.length * 10
        })
        if (r.ok) { page.reload(r.id); nameField.forceActiveFocus(); nameField.selectAll() }
        else page.notify(r)
    }

    function deleteGroup() {
        if (!Security.unlocked) { page.lockedWarn(); return }
        if (page.selectedGroup) deleteDialog.open()
    }

    // ── secciones ────────────────────────────────────────────────────────
    function saveSection(sectionId, name, minSelect, maxSelect, required, sort) {
        if (!Security.unlocked) { page.lockedWarn(); return }
        if (!page.selectedGroup) return
        var r = Modifiers.save_section({
            id: sectionId,
            group_id: page.selectedGroup.id,
            name: name,
            min_select: minSelect,
            max_select: maxSelect,
            required: required,
            sort: sort || 0
        })
        page.notify(r)
        if (r.ok) page.reload(page.selectedGroup.id)
    }

    function addSection() {
        if (!Security.unlocked) { page.lockedWarn(); return }
        if (!page.selectedGroup) return
        var name = newSectionName.text.trim()
        if (!name) {
            Bridge.notify("Falta el nombre", "Escribe el nombre de la sección.", "warning")
            return
        }
        var secs = page.selectedGroup.sections || []
        var r = Modifiers.save_section({
            id: 0, group_id: page.selectedGroup.id, name: name,
            min_select: newSectionMin.value, max_select: newSectionMax.value,
            required: newSectionRequired.checked, sort: secs.length * 10
        })
        if (r.ok) {
            newSectionName.text = ""
            newSectionMin.value = 0
            newSectionMax.value = 1
            newSectionRequired.checked = false
            page.reload(page.selectedGroup.id)
        } else {
            page.notify(r)
        }
    }

    function askDeleteSection(sectionId, name) {
        if (!Security.unlocked) { page.lockedWarn(); return }
        sectionDeleteDialog.sectionId = sectionId
        sectionDeleteDialog.sectionName = name
        sectionDeleteDialog.open()
    }

    // ── opciones ─────────────────────────────────────────────────────────
    function addOption() {
        if (!Security.unlocked) { page.lockedWarn(); return }
        if (!page.selectedGroup) return
        var name = newOptionName.text.trim()
        if (!name) { Bridge.notify("Falta el nombre", "Escribe el nombre de la opción.", "warning"); return }
        var price = Number(newOptionPrice.text || 0)
        if (isNaN(price)) price = 0
        var idx = newOptionSection.currentIndex
        var secId = (idx >= 0 && idx < page.sectionChoiceIds.length)
                    ? page.sectionChoiceIds[idx] : 0
        var opts = page.selectedGroup.options || []
        var r = Modifiers.save_option(page.selectedGroup.id, name, price,
                                      opts.length, 0, true, secId)
        if (r.ok) {
            newOptionName.text = ""
            newOptionPrice.text = ""
            newOptionSection.currentIndex = 0
            page.reload(page.selectedGroup.id)
        } else {
            page.notify(r)
        }
    }

    function saveOption(optId, name, price, available, sort, sectionId) {
        if (!Security.unlocked) { page.lockedWarn(); return }
        if (!page.selectedGroup || !name.trim()) return
        var p = Number(price); if (isNaN(p)) p = 0
        var r = Modifiers.save_option(page.selectedGroup.id, name.trim(), p,
                                      sort, optId, available,
                                      sectionId === undefined ? -1 : sectionId)
        if (!r.ok) page.notify(r)
    }

    function deleteOption(optId) {
        if (!Security.unlocked) { page.lockedWarn(); return }
        page.notify(Modifiers.delete_option(optId))
        page.reload(page.selectedGroup.id)
    }

    function orphanOptions() {
        var g = page.selectedGroup
        if (!g) return []
        var out = []
        var opts = g.options || []
        for (var i = 0; i < opts.length; i++)
            if (!opts[i].section_id) out.push(opts[i])
        return out
    }

    // ── ejemplo ──────────────────────────────────────────────────────────
    function seedExample() {
        if (!Security.unlocked) { page.lockedWarn(); return }
        var r = Modifiers.seed_example()
        if (r.ok) {
            Bridge.notify("Ejemplo creado",
                          "«Arma tu pasta» está listo: un solo grupo con las "
                          + "secciones Tamaño, Pasta, Salsa, Proteína, "
                          + "Vegetales y Aderezo, vinculado al producto.",
                          "success")
            page.reload(0)
            for (var i = 0; i < page.groups.length; i++)
                if (page.groups[i].name === "Arma tu pasta") {
                    page.selectedId = page.groups[i].id
                    break
                }
            page.loadEditor()
        } else {
            page.notify(r)
        }
    }

    Component.onCompleted: reload(0)

    ListModel { id: optionsModel }
    ListModel { id: productsModel }

    Connections {
        target: Modifiers
        function onDataChanged() { /* el recargo se hace tras cada acción */ }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.sectionGap

        SectionHeader {
            Layout.fillWidth: true
            title: "Modificadores"
            subtitle: "Grupos con secciones para productos («Arma tu pasta», hamburguesas, etc.)"
            SecondaryButton {
                iconName: "chef-hat"
                text: "Ejemplo: Arma tu pasta"
                onClicked: page.seedExample()
            }
            PrimaryButton {
                iconName: "plus"
                text: "Nuevo grupo"
                onClicked: page.newGroup()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Theme.cardGap

            // ─────────── columna izquierda: lista de grupos ───────────
            Card {
                Layout.preferredWidth: 340
                Layout.fillHeight: true
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.cardPadding
                    spacing: 8

                    Text {
                        text: "Grupos (" + page.groups.length + ")"
                        font.pixelSize: Theme.fontBody
                        font.weight: Font.DemiBold
                        color: T.text
                    }
                    Text {
                        Layout.fillWidth: true
                        text: "Toca un grupo para editarlo. Un grupo puede usarse en varios productos."
                        font.pixelSize: Theme.fontSmall
                        color: T.textSec
                        wrapMode: Text.WordWrap
                    }

                    ListView {
                        id: groupList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 6
                        boundsBehavior: Flickable.StopAtBounds
                        C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }
                        model: page.groups
                        delegate: Rectangle {
                            id: groupRow
                            required property var modelData
                            width: groupList.width
                            height: 64
                            radius: 8
                            readonly property bool selected: page.selectedId === modelData.id
                            color: selected ? T.selected : (rowMouse.containsMouse ? T.hover : T.surface)
                            border.width: selected ? 2 : 1
                            border.color: selected ? T.accent : T.border

                            // El MouseArea va PRIMERO: si se declara después del
                            // RowLayout tapa el botón de borrar y el clic no llega.
                            MouseArea {
                                id: rowMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: { page.selectedId = modelData.id; page.loadEditor() }
                            }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 12
                                anchors.rightMargin: 8
                                spacing: 8
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.name + (modelData.active ? "" : "  (inactivo)")
                                        font.pixelSize: Theme.fontBody
                                        font.weight: Font.DemiBold
                                        color: modelData.active ? T.text : T.textSec
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        text: (modelData.required ? "Obligatorio" : "Opcional")
                                              + (Number(modelData.section_count) > 0
                                                 ? " · " + modelData.section_count + " secciones"
                                                 : " · " + (modelData.options ? modelData.options.length : 0) + " opciones")
                                              + " · " + modelData.product_count + " producto(s)"
                                        font.pixelSize: Theme.fontSmall
                                        color: T.textSec
                                        elide: Text.ElideRight
                                    }
                                }
                                IconButton {
                                    iconName: "trash-2"
                                    iconColor: T.danger
                                    iconSize: 16
                                    tip: "Eliminar grupo"
                                    onClicked: {
                                        if (!Security.unlocked) { page.lockedWarn(); return }
                                        page.selectedId = modelData.id
                                        page.loadEditor()
                                        deleteDialog.open()
                                    }
                                }
                            }
                        }
                    }

                    EmptyState {
                        visible: page.groups.length === 0
                        Layout.fillWidth: true
                        iconName: "list-checks"
                        title: "Sin modificadores todavía"
                        detail: "Crea tu primer grupo o genera el ejemplo «Arma tu pasta»."
                    }
                }
            }

            // ─────────── columna derecha: editor del grupo ───────────
            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true

                EmptyState {
                    anchors.centerIn: parent
                    visible: !page.selectedGroup
                    iconName: "mouse-pointer-click"
                    title: "Elige un grupo"
                    detail: "Selecciona un grupo de la izquierda o crea uno nuevo."
                }

                C.ScrollView {
                    anchors.fill: parent
                    anchors.margins: Theme.cardPadding
                    clip: true
                    visible: !!page.selectedGroup
                    contentWidth: availableWidth

                    ColumnLayout {
                        width: parent.width
                        spacing: 12

                        Text {
                            text: "Grupo"
                            font.pixelSize: Theme.fontBody
                            font.weight: Font.DemiBold
                            color: T.text
                        }
                        Field {
                            id: nameField
                            Layout.fillWidth: true
                            placeholderOverride: "Ej. Arma tu pasta"
                        }
                        RowLayout {
                            spacing: 16
                            ColumnLayout {
                                spacing: 2
                                Text { text: "Mín. opciones"; font.pixelSize: 12; color: T.textSec }
                                SpinBox { id: minSpin; from: 0; to: 20; value: 0 }
                            }
                            ColumnLayout {
                                spacing: 2
                                Text { text: "Máx. (0 = sin límite)"; font.pixelSize: 12; color: T.textSec }
                                SpinBox { id: maxSpin; from: 0; to: 99; value: 1 }
                            }
                            Item { Layout.fillWidth: true }
                            CheckBox { id: requiredCheck; text: "Obligatorio" }
                            CheckBox { id: activeCheck; text: "Activo" }
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Estas reglas del grupo aplican solo a las opciones SIN sección. "
                                  + "Cada sección tiene sus propias reglas."
                            font.pixelSize: Theme.fontSmall
                            color: T.textMuted
                            wrapMode: Text.WordWrap
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            AppButton {
                                variant: "danger"
                                iconName: "trash-2"
                                text: "Eliminar grupo"
                                onClicked: page.deleteGroup()
                            }
                            Item { Layout.fillWidth: true }
                            PrimaryButton { text: "Guardar grupo"; iconName: "check"; onClicked: page.saveGroup() }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

                        // ─────────── secciones ───────────
                        Text {
                            text: "Secciones"
                            font.pixelSize: Theme.fontBody
                            font.weight: Font.DemiBold
                            color: T.text
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Cada sección (Tamaño, Salsa, Proteína…) tiene sus propias reglas y opciones."
                            font.pixelSize: Theme.fontSmall
                            color: T.textSec
                            wrapMode: Text.WordWrap
                        }

                        Repeater {
                            model: page.selectedGroup ? (page.selectedGroup.sections || []) : []
                            delegate: ColumnLayout {
                                id: secBlock
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 8

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.topMargin: 6
                                    height: 1
                                    color: T.border
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    Field {
                                        id: secName
                                        Layout.fillWidth: true
                                        text: secBlock.modelData.name
                                        placeholderOverride: "Nombre de la sección"
                                    }
                                    ColumnLayout {
                                        spacing: 2
                                        Text { text: "Mín."; font.pixelSize: 12; color: T.textSec }
                                        SpinBox {
                                            id: secMin
                                            from: 0; to: 20
                                            implicitWidth: 96
                                            value: Number(secBlock.modelData.min_select)
                                        }
                                    }
                                    ColumnLayout {
                                        spacing: 2
                                        Text { text: "Máx. (0 = sin límite)"; font.pixelSize: 12; color: T.textSec }
                                        SpinBox {
                                            id: secMax
                                            from: 0; to: 99
                                            implicitWidth: 110
                                            value: Number(secBlock.modelData.max_select)
                                        }
                                    }
                                    CheckBox {
                                        id: secRequired
                                        text: "Obligatoria"
                                        checked: !!secBlock.modelData.required
                                    }
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    Item { Layout.fillWidth: true }
                                    SecondaryButton {
                                        text: "Guardar sección"
                                        iconName: "check"
                                        onClicked: page.saveSection(
                                            secBlock.modelData.id, secName.text,
                                            secMin.value, secMax.value,
                                            secRequired.checked,
                                            secBlock.modelData.sort)
                                    }
                                    IconButton {
                                        iconName: "trash-2"
                                        iconColor: T.danger
                                        tip: "Eliminar sección (sus opciones quedan sin sección)"
                                        onClicked: page.askDeleteSection(
                                            secBlock.modelData.id, secBlock.modelData.name)
                                    }
                                }

                                Repeater {
                                    model: secBlock.modelData.options || []
                                    delegate: Rectangle {
                                        id: secOptionRow
                                        required property var modelData
                                        required property int index
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 44
                                        radius: 6
                                        color: T.rowAlt
                                        RowLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 8
                                            anchors.rightMargin: 4
                                            spacing: 8
                                            Field {
                                                id: secOptName
                                                Layout.fillWidth: true
                                                text: secOptionRow.modelData.name
                                                implicitHeight: 32
                                                onEditingFinished: page.saveOption(
                                                    secOptionRow.modelData.id, text,
                                                    secOptPrice.text, secOptAvail.checked,
                                                    secOptionRow.index, secBlock.modelData.id)
                                            }
                                            Field {
                                                id: secOptPrice
                                                Layout.preferredWidth: 100
                                                implicitHeight: 32
                                                text: Number(secOptionRow.modelData.price_delta).toFixed(2)
                                                validator: DoubleValidator { bottom: -100000; decimals: 2 }
                                                onEditingFinished: page.saveOption(
                                                    secOptionRow.modelData.id, secOptName.text,
                                                    text, secOptAvail.checked,
                                                    secOptionRow.index, secBlock.modelData.id)
                                            }
                                            CheckBox {
                                                id: secOptAvail
                                                text: "Disp."
                                                checked: !!secOptionRow.modelData.available
                                                onToggled: page.saveOption(
                                                    secOptionRow.modelData.id, secOptName.text,
                                                    secOptPrice.text, checked,
                                                    secOptionRow.index, secBlock.modelData.id)
                                            }
                                            IconButton {
                                                iconName: "trash-2"
                                                iconColor: T.danger
                                                iconSize: 16
                                                tip: "Eliminar opción"
                                                onClicked: page.deleteOption(secOptionRow.modelData.id)
                                            }
                                        }
                                    }
                                }
                                Text {
                                    visible: (secBlock.modelData.options || []).length === 0
                                    Layout.fillWidth: true
                                    text: "Sin opciones en esta sección."
                                    font.pixelSize: Theme.fontSmall
                                    color: T.textMuted
                                }
                            }
                        }

                        // ─── añadir sección ───
                        Rectangle { Layout.fillWidth: true; height: 1; color: T.border }
                        Text {
                            text: "Añadir sección"
                            font.pixelSize: Theme.fontBody
                            font.weight: Font.DemiBold
                            color: T.text
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Field {
                                id: newSectionName
                                Layout.fillWidth: true
                                placeholderOverride: "Nombre (ej. Salsa)"
                                onAccepted: page.addSection()
                            }
                            ColumnLayout {
                                spacing: 2
                                Text { text: "Mín."; font.pixelSize: 12; color: T.textSec }
                                SpinBox { id: newSectionMin; from: 0; to: 20; implicitWidth: 96; value: 0 }
                            }
                            ColumnLayout {
                                spacing: 2
                                Text { text: "Máx. (0 = sin límite)"; font.pixelSize: 12; color: T.textSec }
                                SpinBox { id: newSectionMax; from: 0; to: 99; implicitWidth: 110; value: 1 }
                            }
                            CheckBox { id: newSectionRequired; text: "Obligatoria" }
                            SecondaryButton {
                                iconName: "plus"
                                text: "Añadir"
                                onClicked: page.addSection()
                            }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

                        // ─────────── opciones sin sección ───────────
                        Text {
                            text: "Sin sección (regla general)"
                            font.pixelSize: Theme.fontBody
                            font.weight: Font.DemiBold
                            color: T.text
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Opciones que usan las reglas del grupo. Añade una opción aquí o desde el selector de abajo."
                            font.pixelSize: Theme.fontSmall
                            color: T.textSec
                            wrapMode: Text.WordWrap
                        }
                        Repeater {
                            model: page.orphanOptions()
                            delegate: Rectangle {
                                id: orphanRow
                                required property var modelData
                                required property int index
                                Layout.fillWidth: true
                                Layout.preferredHeight: 44
                                radius: 6
                                color: T.rowAlt
                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 8
                                    anchors.rightMargin: 4
                                    spacing: 8
                                    Field {
                                        id: orphanName
                                        Layout.fillWidth: true
                                        text: orphanRow.modelData.name
                                        implicitHeight: 32
                                        onEditingFinished: page.saveOption(
                                            orphanRow.modelData.id, text, orphanPrice.text,
                                            orphanAvail.checked, orphanRow.index, 0)
                                    }
                                    Field {
                                        id: orphanPrice
                                        Layout.preferredWidth: 100
                                        implicitHeight: 32
                                        text: Number(orphanRow.modelData.price_delta).toFixed(2)
                                        validator: DoubleValidator { bottom: -100000; decimals: 2 }
                                        onEditingFinished: page.saveOption(
                                            orphanRow.modelData.id, orphanName.text, text,
                                            orphanAvail.checked, orphanRow.index, 0)
                                    }
                                    CheckBox {
                                        id: orphanAvail
                                        text: "Disp."
                                        checked: !!orphanRow.modelData.available
                                        onToggled: page.saveOption(
                                            orphanRow.modelData.id, orphanName.text,
                                            orphanPrice.text, checked, orphanRow.index, 0)
                                    }
                                    IconButton {
                                        iconName: "trash-2"
                                        iconColor: T.danger
                                        iconSize: 16
                                        tip: "Eliminar opción"
                                        onClicked: page.deleteOption(orphanRow.modelData.id)
                                    }
                                }
                            }
                        }
                        Text {
                            visible: page.orphanOptions().length === 0
                            Layout.fillWidth: true
                            text: "No hay opciones sueltas: todas están en una sección."
                            font.pixelSize: Theme.fontSmall
                            color: T.textMuted
                        }

                        // ─── añadir opción ───
                        Text {
                            text: "Añadir opción"
                            font.pixelSize: Theme.fontBody
                            font.weight: Font.DemiBold
                            color: T.text
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Field {
                                id: newOptionName
                                Layout.fillWidth: true
                                placeholderOverride: "Nueva opción (ej. Pesto)"
                                onAccepted: page.addOption()
                            }
                            Field {
                                id: newOptionPrice
                                Layout.preferredWidth: 110
                                placeholderOverride: "+$0.00"
                                validator: DoubleValidator { bottom: -100000; decimals: 2 }
                                onAccepted: page.addOption()
                            }
                            Combo {
                                id: newOptionSection
                                Layout.preferredWidth: 220
                                model: page.sectionChoices
                            }
                            SecondaryButton {
                                iconName: "plus"
                                text: "Agregar"
                                onClicked: page.addOption()
                            }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: T.border }

                        Text {
                            text: "Productos que usan este grupo"
                            font.pixelSize: Theme.fontBody
                            font.weight: Font.DemiBold
                            color: T.text
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Marca los productos que muestran este grupo al venderse (ej. «Arma tu pasta»)."
                            font.pixelSize: Theme.fontSmall
                            color: T.textSec
                            wrapMode: Text.WordWrap
                        }
                        SearchField {
                            id: productSearch
                            Layout.fillWidth: true
                            Layout.maximumWidth: 420
                            placeholderOverride: "Filtrar productos…"
                        }
                        ListView {
                            id: productsList
                            Layout.fillWidth: true
                            Layout.preferredHeight: 170
                            clip: true
                            spacing: 2
                            model: productsModel
                            boundsBehavior: Flickable.StopAtBounds
                            C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }
                            delegate: Item {
                                required property int pid
                                required property string name
                                required property bool linked
                                visible: productSearch.text.trim() === ""
                                         || name.toLowerCase().indexOf(productSearch.text.trim().toLowerCase()) >= 0
                                height: visible ? 36 : 0
                                width: productsList.width
                                CheckBox {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: name
                                    checked: linked
                                    onToggled: {
                                        if (!Security.unlocked) { page.lockedWarn(); checked = !checked; return }
                                        var r = Modifiers.set_product_link(pid, page.selectedGroup.id, checked)
                                        if (!r.ok) { page.notify(r); checked = !checked }
                                    }
                                }
                            }
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Consejo: el orden de los grupos en el diálogo de venta sigue el orden en que los vinculaste (o el orden alfabético si ya existían)."
                            font.pixelSize: Theme.fontSmall
                            color: T.textMuted
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }
    }

    ConfirmDialog {
        id: deleteDialog
        heading: "Eliminar grupo"
        destructive: true
        confirmText: "Eliminar"
        message: page.selectedGroup
                 ? "Se eliminará «" + page.selectedGroup.name + "» con sus secciones y opciones. Las ventas anteriores conservan su detalle."
                 : ""
        onConfirmed: {
            page.notify(Modifiers.delete_group(page.selectedGroup.id))
            page.selectedId = 0
            page.reload(0)
        }
    }

    ConfirmDialog {
        id: sectionDeleteDialog
        property int sectionId: 0
        property string sectionName: ""
        heading: "Eliminar sección"
        destructive: true
        confirmText: "Eliminar"
        message: "Se eliminará la sección «" + sectionName + "». Sus opciones NO se borran: quedan en «Sin sección (regla general)»."
        onConfirmed: {
            page.notify(Modifiers.delete_section(sectionId))
            page.reload(page.selectedGroup ? page.selectedGroup.id : 0)
        }
    }
}
