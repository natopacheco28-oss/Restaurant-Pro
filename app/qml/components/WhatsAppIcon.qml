import QtQuick

/* Icono de WhatsApp dibujado con Canvas (sin assets externos y sin
   depender de ShapePath, que Qt 6.12 ya no expone como SVG path).
   Tamaño recomendado: 12–20 px junto a un número de teléfono. */
Item {
    id: root
    width: 16
    height: 16
    property color fill: "#25D366"

    Canvas {
        id: canvas
        anchors.fill: parent
        antialiasing: true
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var s = width / 16
            // círculo verde exterior
            ctx.fillStyle = String(root.fill)
            ctx.beginPath()
            ctx.arc(8 * s, 8 * s, 8 * s, 0, Math.PI * 2)
            ctx.fill()
            // burbuja blanca + cola
            ctx.fillStyle = "#FFFFFF"
            ctx.beginPath()
            ctx.arc(8 * s, 7.5 * s, 5.1 * s, 0, Math.PI * 2)
            ctx.fill()
            ctx.beginPath()
            ctx.moveTo(4.1 * s, 11.8 * s)
            ctx.lineTo(2.9 * s, 14.9 * s)
            ctx.lineTo(6.1 * s, 13.2 * s)
            ctx.closePath()
            ctx.fill()
            // auricular verde (arco estilo WhatsApp)
            ctx.strokeStyle = String(root.fill)
            ctx.lineWidth = 1.7 * s
            ctx.lineCap = "round"
            ctx.beginPath()
            ctx.arc(8 * s, 7.5 * s, 2.9 * s, 0.72 * Math.PI, 1.98 * Math.PI)
            ctx.stroke()
        }
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
    }
}
