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
<<<<<<< HEAD
            "vistas": [{"clave": v.clave, "nombre": v.nombre, "excel": v.excel is not None} for v in c.vistas],
=======
            "vistas": [{"clave": v.clave, "nombre": v.nombre, "excel": v.excel} for v in c.vistas],
>>>>>>> 3840ca6f94819e44ac0ef4ed0600f53e01f7c81b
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
    if vista.excel is None:
        raise HTTPException(status_code=400, detail="La descarga en Excel de esta vista todavía no está lista.")
    if hasta < desde:
        raise HTTPException(status_code=400, detail="La fecha final es anterior a la inicial.")
    paquete = _leer_paquete(vista, fuente)
    datos_excel = vista.excel(paquete)
    filas = reporte_excel.filtrar(datos_excel.filas, desde.isoformat(), hasta.isoformat(),
                                  turno, parte, defecto)
    if len(filas) > config.excel_max_filas:
        raise HTTPException(
            status_code=400,
            detail=(f"El rango tiene {len(filas):,} registros y el máximo por archivo es "
                    f"{config.excel_max_filas:,}. Elige un rango más corto."),
        )
    # Hoja con el nombre del cliente; si tiene varias vistas, el de la vista (Ficosa, Arnés).
    titulo = cliente.nombre if len(cliente.vistas) == 1 else vista.nombre
    contenido = reporte_excel.armar_libro(filas, datos_excel.catalogo, titulo,
                                          prefijo_defecto=datos_excel.prefijo_defecto,
                                          unidad=datos_excel.unidad,
                                          titulo_barras=datos_excel.titulo_barras)
    nombre = f"inspeccion_{cliente.clave}" + (f"_{vista.clave}" if vista.clave != cliente.clave and len(cliente.vistas) > 1 else "")
    nombre += f"_{desde}"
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
