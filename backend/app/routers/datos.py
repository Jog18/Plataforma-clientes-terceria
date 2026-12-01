"""Rutas de datos del dashboard.

Un "router" es un grupo de rutas con un prefijo común (/api). main.py lo
registra en la app. Las rutas de login viven en routers/auth.py.

/api/datos y /api/excel exigen sesión: `obtener_cliente` depende de `usuario_actual`, que
responde 401 si no hay cookie válida. /api/salud sigue pública porque Render
la usa para vigilar el servicio.

Cliente y vista se eligen con ?cliente=ficosa&vista=arnes. Sin ellos se
entrega HBPO, como siempre. /api/clientes dice qué puede elegir cada usuario.
"""

from datetime import date

import gspread
from fastapi import APIRouter, Depends, HTTPException, Response

from app.clientes import Cliente, Vista
from app.config import config
from app.dependencias import (
    clientes_visibles,
    obtener_cliente,
    obtener_fuente,
    obtener_vista,
    usuario_actual,
)
from app.fuentes.gsheets import FuenteGoogleSheets
from app.servicios import excel as reporte_excel
from app.usuarios import Usuario

router = APIRouter(prefix="/api", tags=["datos"])


@router.get("/salud")
def salud():
    """Responde si el servidor está vivo. Render lo usa para vigilarlo."""
    return {"estado": "ok"}


@router.get("/clientes")
def clientes(usuario: Usuario = Depends(usuario_actual)):
    """Los clientes y vistas que este usuario puede elegir (para el selector)."""
    return [
        {
            "clave": c.clave,
            "nombre": c.nombre,
            "vistas": [{"clave": v.clave, "nombre": v.nombre, "excel": v.excel} for v in c.vistas],
        }
        for c in clientes_visibles(usuario)
    ]


@router.get("/datos")
def datos(
    refrescar: bool = False,
    cliente: Cliente = Depends(obtener_cliente),
    vista: Vista = Depends(obtener_vista),
    fuente: FuenteGoogleSheets = Depends(obtener_fuente),
):
    """Paquete completo de registros limpios para el dashboard.

    Normalmente sale de la copia guardada (hasta `cache_segundos`). Con
    `?refrescar=1`, que usa el botón "Actualizar", se lee la hoja de nuevo,
    salvo que la copia tenga menos de `refresco_minimo_segundos`.
    """
    if refrescar:
        fuente.refrescar(config.refresco_minimo_segundos)
    paquete = _leer_paquete(vista, fuente)
    paquete["cliente"] = cliente.nombre
    paquete["clave_cliente"] = cliente.clave
    paquete["vista"] = vista.clave
    return paquete


@router.get("/excel")
def excel(
    desde: date,
    hasta: date,
    turno: str = "",
    parte: str = "",
    defecto: str = "",
    cliente: Cliente = Depends(obtener_cliente),
    vista: Vista = Depends(obtener_vista),
    fuente: FuenteGoogleSheets = Depends(obtener_fuente),
):
    """Reporte en Excel de un día o rango de días de producción (6:00 a 5:59).

    turno, parte y defecto son los filtros opcionales del tablero.
    """
    if not vista.excel:
        raise HTTPException(status_code=400, detail="La descarga en Excel de esta vista todavía no está lista.")
    if hasta < desde:
        raise HTTPException(status_code=400, detail="La fecha final es anterior a la inicial.")
    paquete = _leer_paquete(vista, fuente)
    filas = reporte_excel.filtrar(paquete["filas"], desde.isoformat(), hasta.isoformat(),
                                  turno, parte, defecto)
    contenido = reporte_excel.armar_libro(filas, paquete["defectos"], cliente.nombre)
    nombre = f"inspeccion_{cliente.nombre.lower()}_{desde}"
    if hasta != desde:
        nombre += f"_a_{hasta}"
    return Response(
        content=contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{nombre}.xlsx"'},
    )


def _leer_paquete(vista: Vista, fuente: FuenteGoogleSheets) -> dict:
    """Lee las pestañas de la vista y regresa el paquete de filas limpias."""
    try:
        tablas = [fuente.leer_tabla(pestana) for pestana in vista.pestanas]
    except FileNotFoundError as error:
        raise HTTPException(status_code=500, detail=str(error))
    except gspread.exceptions.WorksheetNotFound as error:
        raise HTTPException(status_code=500, detail=f"No existe la pestaña {error}")
    except gspread.exceptions.APIError as error:
        raise HTTPException(status_code=502, detail=f"Google respondió con error: {error}")
    return vista.construir(*tablas)
