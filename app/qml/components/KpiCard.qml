import QtQuick

/* Compatibilidad: KpiCard = StatCard (title, value, detail, accentKind). */
StatCard {
    property string accentKind: "accent"
    kind: accentKind
}
