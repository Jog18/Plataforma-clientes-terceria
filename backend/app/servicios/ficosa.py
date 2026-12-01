"""Limpieza de los registros de Ficosa (pestañas "Ficosa" y "Arnes").

A diferencia de HBPO, en Ficosa cada fila es un escaneo y el resultado viene
como texto (STATUS), así que los conteos salen de contar filas. Las filas
limpias usan los mismos nombres que HBPO (insp, ok, nok, defectos...) para
que el tablero pueda reutilizar sus cálculos.

Reglas acordadas con Jesús (2026-11-30):
    Pestaña Ficosa
        cada fila      = 1 contenedor (UNIDADES_POR_FILA, por si cambia)
        STATUS vacío   = OK  (no hay diferencia con "OK")
        STATUS "NOK"   = NOK (se llama NOK, no scrap)
        ISSUE          = defecto; "A , B" son dos defectos
    Pestaña Arnes
        cada fila      = 1 arnés
        STATUS vacío   = OK
        "OK RETRABAJO" = se retrabajó y quedó bien
    Ambas
        turnos y día de producción igual que HBPO (6:00 a 5:59); si la hora
        viene vacía, el registro cuenta para la FECHA tal como viene.
"""

import re
import unicodedata
from datetime import datetime

from app.servicios.inspeccion import (
    _hora_ordenable,
    a_fecha,
    dia_produccion,
    limpiar_texto,
    normalizar_hora,
)

# ---- nombres de columna en la hoja ------------------------------------------

COL_FECHA = "FECHA"
COL_TURNO = "TURNO"
COL_HORA = "HORA"
COL_QR = "SCAN QR"
COL_PKN = "PKN"
COL_SECUENCIA = "SECUENCIA"
COL_PARTE = "N° DE PARTE"
COL_STATUS = "STATUS"
COL_ISSUE = "ISSUE"
COL_LADO = "LADO"
COL_COMENTARIOS = "COMENTARIOS"

# Cuántas unidades representa cada fila de la pestaña Ficosa. Hoy cada fila
# es un contenedor; si después se decide contar piezas, se cambia aquí.
UNIDADES_POR_FILA = 1
UNIDAD = "contenedor"


# ---- turnos y horas ------------------------------------------------------------

TURNOS = {"1": "1ro", "2": "2do", "3": "3ro"}


def normalizar_turno(texto: str) -> str:
    """'1°' -> '1ro', '3º' -> '3ro', '2do' -> '2do'. Lo demás se deja igual."""
    texto = limpiar_texto(texto)
    numero = re.match(r"^([123])\s*(°|º|o|ro|do|er)?\.?$", texto, re.IGNORECASE)
    return TURNOS[numero.group(1)] if numero else texto


PATRON_AM_PM = re.compile(r"^(.*?)\s*([ap])\.?\s*m\.?$", re.IGNORECASE)


def hora_24(texto: str) -> str:
    """'6:47:43 a.m.' -> '06:47:43', '12:09:34 p.m.' -> '12:09:34',
    '1:05:00 p.m.' -> '13:05:00', '12:30:00 a.m.' -> '00:30:00',
    '16:18:00' -> '16:18:00'. Vacía -> ''."""
    texto = limpiar_texto(texto)
    am_pm = PATRON_AM_PM.match(texto)
    if not am_pm:
        return normalizar_hora(texto)
    hora = normalizar_hora(am_pm.group(1))
    if not re.match(r"^\d{2}:\d{2}:\d{2}$", hora):
        return texto
    h = int(hora[:2]) % 12
    if am_pm.group(2).lower() == "p":
        h += 12
    return f"{h:02d}{hora[2:]}"


# ---- números de parte -----------------------------------------------------------

# Casos que la regla general no corrige: 'como queda sin espacios' -> 'correcto'.
CORRECCIONES_PARTE: dict[str, str] = {
    "8MB875410L9B9": "8MB857410L9B9",   # 875 en lugar de 857, error de captura
}


# Cuando ni la columna ni el QR traen número de parte (Jesús, 2026-11-30).
SIN_PARTE = "SIN PARTE"


def parte_del_qr(qr: str) -> str:
    """El QR trae el número de parte entre el 3er y 4to '_':
    'KLT20_2844_2613539160_ 8MC 857 410 C  9B9_0000339974_...' -> ' 8MC 857 410 C  9B9'."""
    campos = (qr or "").split("_")
    return campos[3] if len(campos) > 3 else ""


def estandarizar_parte_ficosa(texto: str, qr: str = "") -> str:
    """Mayúsculas y sin espacios: ' 8MB 857 410 G  9B9' -> '8MB857410G9B9'.
    Si viene vacío, se toma del QR; si tampoco, queda "SIN PARTE".
    Las partes sin letra ('8MB8574109B9') se dejan como un número aparte."""
    parte = re.sub(r"\s+", "", texto or "").upper()
    if not parte:
        parte = re.sub(r"\s+", "", parte_del_qr(qr)).upper()
    return CORRECCIONES_PARTE.get(parte, parte) or SIN_PARTE


# ---- defectos ---------------------------------------------------------------------

# Llave sin acentos -> nombre con el que se muestra. Se agrega una línea por
# cada variante nueva que aparezca en la hoja.
CORRECCIONES_DEFECTO: dict[str, str] = {
    "PIEL NARANJA": "PIEL DE NARANJA",
    "CONTAMIDADO CABELLO": "CONTAMINADO CABELLO",
    "CRATER": "CRÁTER",
    "RAYON": "RAYÓN",
}


def _sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def limpiar_defectos(issue: str) -> list[str]:
    """'HERVIDO , Piel de naranja' -> ['HERVIDO', 'PIEL DE NARANJA'].
    'piel naranja' -> ['PIEL DE NARANJA']. Vacío -> []."""
    defectos = []
    for pedazo in (issue or "").split(","):
        nombre = limpiar_texto(pedazo).upper()
        if not nombre:
            continue
        llave = _sin_acentos(nombre)
        nombre = CORRECCIONES_DEFECTO.get(llave, nombre)
        if nombre not in defectos:
            defectos.append(nombre)
    return defectos


# ---- pestaña Ficosa -----------------------------------------------------------------

def _fecha_y_hora(fila: dict, hora: str):
    fecha = a_fecha(fila.get(COL_FECHA, ""))
    if fecha is None:
        return None, None
    return fecha.isoformat(), dia_produccion(fecha, hora).isoformat()


def limpiar_registro_ficosa(fila: dict, numero: int) -> dict | None:
    """Una fila cruda de la pestaña Ficosa -> registro limpio. None si no tiene fecha."""
    hora = hora_24(fila.get(COL_HORA, ""))
    fecha, dia = _fecha_y_hora(fila, hora)
    if fecha is None:
        return None

    status = limpiar_texto(fila.get(COL_STATUS, "")).upper()
    es_nok = status == "NOK"
    nok = UNIDADES_POR_FILA if es_nok else 0
    qr = limpiar_texto(fila.get(COL_QR, ""))

    return {
        "id": str(numero),
        "fecha": fecha,
        "dia_produccion": dia,
        "turno": normalizar_turno(fila.get(COL_TURNO, "")),
        "hora": hora,
        "parte": estandarizar_parte_ficosa(_columna_parte(fila), qr),
        "pkn": limpiar_texto(fila.get(COL_PKN, "")),
        "qr": qr,
        "secuencia": limpiar_texto(fila.get(COL_SECUENCIA, "")),
        "status": "NOK" if es_nok else "OK",
        "insp": UNIDADES_POR_FILA,
        "nok": nok,
        "ok": UNIDADES_POR_FILA - nok,
        "lado": limpiar_texto(fila.get(COL_LADO, "")).upper(),
        "comentarios": limpiar_texto(fila.get(COL_COMENTARIOS, "")),
        "defectos": [{"defecto": d, "cantidad": UNIDADES_POR_FILA, "texto": ""}
                     for d in limpiar_defectos(fila.get(COL_ISSUE, ""))],
    }


def _columna_parte(fila: dict) -> str:
    """'N° DE PARTE' puede venir con ° o con º; se busca la columna que diga PARTE."""
    if COL_PARTE in fila:
        return fila[COL_PARTE]
    return next((v for k, v in fila.items() if "PARTE" in k.upper()), "")


def construir_paquete_ficosa(filas: list[dict]) -> dict:
    registros, descartados = _limpiar_todas(filas, limpiar_registro_ficosa)
    return {
        **_encabezado("Ficosa", "ficosa", registros, descartados),
        "unidad": UNIDAD,
        "defectos": sorted({d["defecto"] for r in registros for d in r["defectos"]}),
        "partes": sorted({r["parte"] for r in registros if r["parte"]}),
        "filas": registros,
    }


# ---- pestaña Arnes --------------------------------------------------------------------

def limpiar_registro_arnes(fila: dict, numero: int) -> dict | None:
    """Una fila cruda de la pestaña Arnes -> registro limpio. None si no tiene fecha."""
    hora = hora_24(fila.get(COL_HORA, ""))
    fecha, dia = _fecha_y_hora(fila, hora)
    if fecha is None:
        return None

    status = limpiar_texto(fila.get(COL_STATUS, "")).upper()
    retrabajo = 1 if "RETRABAJO" in status else 0

    return {
        "id": str(numero),
        "fecha": fecha,
        "dia_produccion": dia,
        "turno": normalizar_turno(fila.get(COL_TURNO, "")),
        "hora": hora,
        "pkn": limpiar_texto(fila.get(COL_PKN, "")),
        "status": "OK RETRABAJO" if retrabajo else "OK",
        "insp": 1,
        "ok": 1,
        "retrabajo": retrabajo,
        "lado": limpiar_texto(fila.get(COL_LADO, "")).upper(),
        "comentarios": limpiar_texto(fila.get(COL_COMENTARIOS, "")),
    }


def construir_paquete_arnes(filas: list[dict]) -> dict:
    registros, descartados = _limpiar_todas(filas, limpiar_registro_arnes)
    return {
        **_encabezado("Ficosa", "arnes", registros, descartados),
        "unidad": "arnés",
        "lados": sorted({r["lado"] for r in registros if r["lado"]}),
        "filas": registros,
    }


# ---- comunes -------------------------------------------------------------------------

def _limpiar_todas(filas: list[dict], limpiar) -> tuple[list[dict], int]:
    registros, descartados = [], 0
    # numero = consecutivo de la fila con datos (las filas vacías no cuentan).
    for numero, fila in enumerate(filas, start=2):
        limpio = limpiar(fila, numero)
        if limpio is None:
            descartados += 1
        else:
            registros.append(limpio)
    registros.sort(key=lambda r: (r["fecha"], _hora_ordenable(r["hora"])))
    return registros, descartados


def _encabezado(cliente: str, vista: str, registros: list[dict], descartados: int) -> dict:
    return {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "cliente": cliente,
        "vista": vista,
        "total_registros": len(registros),
        "descartados": descartados,
        "turnos": sorted({r["turno"] for r in registros if r["turno"]}),
    }
