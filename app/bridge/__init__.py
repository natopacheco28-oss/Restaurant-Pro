"""Capa de puentes entre los servicios Python y la interfaz QML (Qt Quick).

Arquitectura:
- Python: lógica de negocio (servicios), SQLite, impresión, seguridad.
- QML: interfaz, navegación, animaciones, formularios y tablas.
- Este paquete expone los servicios a QML como controladores (QObject con
  Slots/Properties/Signals) y modelos (QAbstractListModel) — sin lógica de
  negocio compleja en QML.

`install(ctx)` crea los controladores, los registra como propiedades de
contexto del motor QML y conecta el SignalBus para refrescar los modelos
automáticamente cuando cambian los datos.
"""
from __future__ import annotations

from app.bridge.models import TableModel
from app.bridge.registry import install

__all__ = ["TableModel", "install"]
