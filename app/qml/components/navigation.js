.pragma library
// Estructura del menú principal de Restaurant Pro (grupos → módulos).
// `key` identifica la página en MainWindow; `icon` es un icono Lucide.
var groups = [
    { title: "PRINCIPAL", items: [
        { key: "inicio", label: "Inicio", icon: "layout-dashboard" },
        { key: "pos", label: "Punto de venta", icon: "shopping-cart" },
        { key: "pedidos", label: "Pedidos", icon: "clipboard-list" },
        { key: "mesas", label: "Mesas", icon: "armchair" } ] },
    { title: "CATÁLOGO", items: [
        { key: "productos", label: "Productos", icon: "utensils" },
        { key: "categorias", label: "Categorías", icon: "tags" },
        { key: "modificadores", label: "Modificadores", icon: "list-checks" },
        { key: "inventario", label: "Inventario", icon: "boxes" } ] },
    { title: "ADMINISTRACIÓN", items: [
        { key: "clientes", label: "Clientes", icon: "users" },
        { key: "proveedores", label: "Proveedores", icon: "truck" },
        { key: "compras", label: "Compras", icon: "shopping-bag" },
        { key: "gastos", label: "Gastos", icon: "wallet" },
        { key: "empleados", label: "Empleados", icon: "id-card" } ] },
    { title: "ANÁLISIS", items: [
        { key: "reportes", label: "Reportes", icon: "file-text" },
        { key: "estadisticas", label: "Estadísticas", icon: "chart-column" } ] },
    { title: "SISTEMA", items: [
        { key: "configuracion", label: "Configuración", icon: "settings" },
        { key: "respaldos", label: "Copias de seguridad", icon: "database-backup" },
        { key: "ayuda", label: "Ayuda", icon: "circle-help" } ] }
];

// Orden plano (índice de la pila de páginas)
var order = [];
for (var g = 0; g < groups.length; g++)
    for (var i = 0; i < groups[g].items.length; i++)
        order.push(groups[g].items[i].key);

function indexOf(key) { return order.indexOf(key); }

function info(key) {
    for (var g = 0; g < groups.length; g++)
        for (var i = 0; i < groups[g].items.length; i++)
            if (groups[g].items[i].key === key)
                return { label: groups[g].items[i].label, icon: groups[g].items[i].icon,
                         group: groups[g].title.charAt(0)
                                + groups[g].title.slice(1).toLowerCase() };
    return { label: "", icon: "", group: "" };
}

// Índices de la navegación anterior (Bridge.navigate(int) heredado)
var legacy = ["pos", "productos", "clientes", "inventario", "compras",
              "estadisticas", "pedidos", "configuracion"];
