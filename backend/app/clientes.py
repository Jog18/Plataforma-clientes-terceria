"""Catálogo de clientes y sus vistas.

Cada cliente tiene un Google Sheet y una o más "vistas". Una vista es un
tablero: qué pestañas se leen y qué función las limpia.

    HBPO    1 vista:  inspeccion (pestañas "Inspeccion HBPO" + "Detalle Defectos")
    Ficosa  2 vistas: ficosa (pestaña "Ficosa") y arnes (pestaña "Arnes")

Para agregar un cliente nuevo se agrega una entrada en CLIENTES. Más adelante
este catálogo puede vivir en una base de datos.
"""

from dataclasses import dataclass
from typing import Callable

from app.config import config
from app.servicios import excel, ficosa, inspeccion


@dataclass(frozen=True)
class Vista:
    clave: str                       # para URLs: ?vista=arnes
    nombre: str                      # como se muestra en el botón
    pestanas: tuple[str, ...]        # pestañas del Sheet, en el orden que espera `construir`
    construir: Callable[..., dict]   # recibe las filas de cada pestaña y regresa el paquete
    # Convierte el paquete al formato estándar del Excel (None = sin Excel).
    excel: Callable[[dict], "excel.DatosExcel"] | None = None


@dataclass(frozen=True)
class Cliente:
    clave: str               # identificador corto, para URLs y permisos
    nombre: str              # como se muestra en pantalla
    sheet_id: str
    vistas: tuple[Vista, ...]

    def vista(self, clave: str | None = None) -> Vista | None:
        """La vista pedida, o la primera si no se pide ninguna."""
        if not clave:
            return self.vistas[0]
        return next((v for v in self.vistas if v.clave == clave), None)


CLIENTES: dict[str, Cliente] = {
    "hbpo": Cliente(
        clave="hbpo",
        nombre="HBPO",
        sheet_id=config.sheet_id,
        vistas=(
            Vista(
                clave="inspeccion",
                nombre="Inspección",
                pestanas=(config.pestana_inspeccion, config.pestana_defectos),
                construir=inspeccion.construir_paquete,
                excel=excel.formato_hbpo,
            ),
        ),
    ),
    "ficosa": Cliente(
        clave="ficosa",
        nombre="Ficosa",
        sheet_id=config.ficosa_sheet_id,
        vistas=(
            Vista(clave="ficosa", nombre="Ficosa", pestanas=("Ficosa",),
                  construir=ficosa.construir_paquete_ficosa, excel=excel.formato_ficosa),
            Vista(clave="arnes", nombre="Arnés", pestanas=("Arnes",),
                  construir=ficosa.construir_paquete_arnes, excel=excel.formato_arnes),
        ),
    ),
}

CLIENTE_POR_DEFECTO = "hbpo"
