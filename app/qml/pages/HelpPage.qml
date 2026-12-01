import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import Theme
import "../components"

/*
 * Ayuda: guías rápidas por módulo (con buscador), atajos de teclado,
 * soporte técnico y datos de la versión instalada.
 */
ScrollPage {
    id: page

    readonly property var topics: [
        { icon: "shopping-cart", key: "pos", title: "Vender en el punto de venta",
          text: "Abre la caja con F4 indicando el fondo inicial. Toca un producto para agregarlo al ticket, ajusta cantidades con + y −, aplica descuento o propina y pulsa «Cobrar»: se abre la ventana de cobro y comanda, donde eliges cliente, mesa, mesero y nota, el método de pago y, en efectivo, el cambio se calcula solo. Al confirmar se cobra y la comanda llega a Cocina. Al final del turno haz el corte de caja con F4." },
        { icon: "clipboard-list", key: "pedidos", title: "Comandas y cocina",
          text: "Las comandas llegan desde la APK de meseros o se crean en la PC con F2. En Pedidos avanza cada orden: Pendiente → En preparación → Lista → Entregada. Filtra por mesa para ver solo sus órdenes." },
        { icon: "armchair", key: "mesas", title: "Mesas",
          text: "Registra las mesas con su número de lugares; los meseros las ven en la APK. El plano muestra en vivo qué mesas están libres, ocupadas o con platillos listos para entregar." },
        { icon: "utensils", key: "productos", title: "Productos y categorías",
          text: "Crea categorías (Bebidas, Postres…) y ordénalas con las flechas. Cada producto lleva nombre, precio, categoría, foto y receta opcional para descontar insumos al vender. Desactiva un producto para ocultarlo sin borrarlo." },
        { icon: "boxes", key: "inventario", title: "Inventario y compras",
          text: "Registra insumos con unidad, stock mínimo y proveedor. Las entradas, salidas y mermas quedan en el kardex. Genera la lista de compras sugerida según el stock mínimo y conviértela en entradas al recibir la mercancía." },
        { icon: "wallet", key: "gastos", title: "Gastos y proveedores",
          text: "En Gastos registra renta, servicios, nómina y otros egresos con su categoría y método de pago. Vincúlalos a un proveedor del directorio. Reportes resta estos gastos de las ventas para mostrar el resultado del periodo." },
        { icon: "users", key: "empleados", title: "Empleados y APK",
          text: "Da de alta a meseros y cocina con nombre y PIN. En la APK eligen su rol e inician sesión en la misma red WiFi o Ethernet. La IP para conectar está en Configuración → Cocina / Red." },
        { icon: "chart-column", key: "reportes", title: "Reportes y estadísticas",
          text: "Reportes muestra el estado de resultados del periodo (ventas − gastos − merma) y exporta ventas, gastos y productos a Excel o CSV. Estadísticas grafica ventas por día, hora, método de pago y el consumo de insumos." },
        { icon: "database-backup", key: "respaldos", title: "Copias de seguridad",
          text: "Crea respaldos cuando quieras y activa el respaldo automático al cerrar. Para restaurar elige un respaldo de la lista o un archivo .db; antes se guarda una copia de los datos actuales." },
        { icon: "lock", key: "configuracion", title: "Seguridad y edición",
          text: "Las acciones que modifican datos piden desbloquear la edición con la contraseña de administrador (menú de usuario). Cambia la contraseña y los datos del negocio en Configuración." }
    ]
    readonly property var shortcuts: [
        { k: "F1", d: "Buscar producto" }, { k: "F2", d: "Nueva comanda" }, { k: "F4", d: "Caja: abrir o corte" },
        { k: "Ctrl + B", d: "Mostrar u ocultar el menú lateral" }, { k: "Ctrl + 1 … 9", d: "Ir a los módulos principales" },
        { k: "F11", d: "Pantalla completa" }, { k: "Esc", d: "Cerrar diálogos / limpiar búsqueda" }
    ]
    readonly property var filtered: {
        var q = search.text.trim().toLowerCase()
        if (q.length === 0) return topics
        return topics.filter(function (t) {
            return (t.title + " " + t.text).toLowerCase().indexOf(q) >= 0
        })
    }

    SectionHeader {
        Layout.fillWidth: true
        title: "Ayuda"
        subtitle: "Guías rápidas, atajos de teclado y soporte técnico"
        SearchField {
            id: search
            Layout.preferredWidth: 280
            placeholderOverride: "Buscar en la ayuda…"
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: page.contentWidth >= 1000 ? 3 : 1
        columnSpacing: Theme.cardGap
        rowSpacing: Theme.cardGap

        // ---------- guías ----------
        ColumnLayout {
            Layout.fillWidth: true
            Layout.columnSpan: page.contentWidth >= 1000 ? 2 : 1
            Layout.preferredWidth: 2
            Layout.alignment: Qt.AlignTop
            spacing: Theme.cardGap

            Repeater {
                model: page.filtered
                delegate: Card {
                    required property var modelData
                    Layout.fillWidth: true
                    compact: true
                    RowLayout {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        spacing: 14
                        Rectangle {
                            Layout.preferredWidth: 40; Layout.preferredHeight: 40
                            Layout.alignment: Qt.AlignTop
                            radius: 10
                            color: T.selected
                            Icon { anchors.centerIn: parent; name: modelData.icon; size: Theme.iconNav; color: T.accent }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text {
                                Layout.fillWidth: true
                                text: modelData.title
                                font.pixelSize: Theme.fontNormal
                                font.weight: Font.DemiBold
                                color: T.text
                            }
                            Text {
                                Layout.fillWidth: true
                                text: modelData.text
                                font.pixelSize: Theme.fontBody
                                color: T.textSec
                                wrapMode: Text.WordWrap
                                lineHeight: 1.25
                            }
                        }
                        AppButton {
                            Layout.alignment: Qt.AlignTop
                            variant: "ghost"
                            size: "small"
                            text: "Abrir"
                            iconName: "arrow-right"
                            onClicked: window.navigate(modelData.key)
                        }
                    }
                }
            }
            EmptyState {
                visible: page.filtered.length === 0
                Layout.fillWidth: true
                Layout.preferredHeight: 240
                iconName: "search-x"
                title: "Sin resultados"
                detail: "Prueba con otras palabras."
            }
        }

        // ---------- lateral ----------
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            spacing: Theme.cardGap

            Card {
                Layout.fillWidth: true
                title: "Soporte técnico"
                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    spacing: 12
                    RowLayout {
                        spacing: 10
                        Rectangle {
                            Layout.preferredWidth: 40; Layout.preferredHeight: 40
                            radius: 10
                            color: T.successBg
                            WhatsAppIcon { anchors.centerIn: parent; width: 20; height: 20 }
                        }
                        ColumnLayout {
                            spacing: 1
                            Text { text: "986-110-7921"; font.pixelSize: Theme.fontSubtitle; font.weight: Font.DemiBold; color: T.text }
                            Text { text: "WhatsApp · soporte y desarrollo a la medida"; font.pixelSize: Theme.fontSmall; color: T.textSec }
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: "Al pedir soporte indica la versión instalada y, si es posible, una captura del mensaje."
                        font.pixelSize: Theme.fontSmall
                        color: T.textSec
                        wrapMode: Text.WordWrap
                    }
                }
            }

            Card {
                Layout.fillWidth: true
                title: "Atajos de teclado"
                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    spacing: 10
                    Repeater {
                        model: page.shortcuts
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 10
                            Rectangle {
                                Layout.preferredWidth: Math.max(56, keyText.implicitWidth + 16)
                                Layout.preferredHeight: 26
                                radius: 6
                                color: T.subtle
                                border.width: 1
                                border.color: T.borderStrong
                                Text {
                                    id: keyText
                                    anchors.centerIn: parent
                                    text: modelData.k
                                    font.pixelSize: Theme.fontSmall
                                    font.weight: Font.DemiBold
                                    color: T.text
                                }
                            }
                            Text {
                                Layout.fillWidth: true
                                text: modelData.d
                                font.pixelSize: Theme.fontBody
                                color: T.textSec
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }

            Card {
                Layout.fillWidth: true
                title: "Acerca de"
                ColumnLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    spacing: 8
                    RowLayout {
                        spacing: 12
                        Image {
                            Layout.preferredWidth: 40; Layout.preferredHeight: 40
                            source: Bridge.logoUrl
                            fillMode: Image.PreserveAspectFit
                            sourceSize: Qt.size(80, 80)
                            visible: status === Image.Ready
                        }
                        ColumnLayout {
                            spacing: 1
                            Text { text: "Restaurant Pro"; font.pixelSize: Theme.fontSubtitle; font.weight: Font.DemiBold; color: T.text }
                            Text { text: "Versión " + Bridge.app_version(); font.pixelSize: Theme.fontSmall; color: T.textSec }
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: "Software administrador de restaurantes. Desarrollado por Nathanael Pacheco."
                        font.pixelSize: Theme.fontSmall
                        color: T.textSec
                        wrapMode: Text.WordWrap
                    }
                    Text {
                        Layout.fillWidth: true
                        text: "Los datos viven en la carpeta «data» junto al programa y los respaldos en «backups»."
                        font.pixelSize: Theme.fontSmall
                        color: T.textSec
                        wrapMode: Text.WordWrap
                    }
                    Text {
                        Layout.fillWidth: true
                        text: "Iconos: Lucide (licencia ISC)."
                        font.pixelSize: Theme.fontCaption
                        color: T.textMuted
                    }
                }
            }
        }
    }
}
