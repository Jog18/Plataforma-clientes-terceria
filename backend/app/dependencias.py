"""Dependencias de FastAPI.

Una dependencia es una función que FastAPI ejecuta antes de la ruta y cuyo
resultado le entrega como parámetro (`Depends`). Aquí se concentran las
preguntas "¿quién pide?", "¿qué cliente pide?" y "¿de dónde saco sus datos?".

Cadena para una petición a /api/datos:
    usuario_actual  -> lee la cookie, valida firma y vigencia; 401 si no hay.
    obtener_cliente -> qué cliente quiere ver (?cliente=) y si tiene permiso; 403 si no.
    obtener_vista   -> qué tablero de ese cliente (?vista=); 404 si no existe.
    obtener_fuente  -> la conexión (con caché) a la hoja de ese cliente.
"""

from fastapi import Cookie, Depends, HTTPException, Query, Request

from app.clientes import CLIENTE_POR_DEFECTO, CLIENTES, Cliente, Vista
from app.config import config
from app.fuentes.gsheets import FuenteGoogleSheets
from app.seguridad.intentos import LimiteIntentos
from app.seguridad.sesiones import NOMBRE_COOKIE, GestorSesiones, Sesion, huella_de
from app.usuarios import Usuario, buscar_usuario

# Objetos compartidos entre todas las peticiones.
sesiones = GestorSesiones(
    secret_key=config.secret_key,
    horas=config.sesion_horas,
    produccion=config.produccion,
)
intentos = LimiteIntentos(
    maximo=config.intentos_maximos,
    bloqueo_minutos=config.bloqueo_minutos,
)
_fuentes: dict[str, FuenteGoogleSheets] = {}


# ---- quién pide -----------------------------------------------------------

def ip_del_visitante(request: Request) -> str:
    """IP real del visitante. En Render llega por X-Forwarded-For.

    Solo se confía en esa cabecera en producción (detrás del proxy de Render);
    en tu máquina cualquiera podría inventarla.
    """
    if config.produccion:
        reenviada = request.headers.get("x-forwarded-for", "")
        if reenviada:
            return reenviada.split(",")[0].strip()
    return request.client.host if request.client else "desconocida"


def sesion_actual(sesion: str | None = Cookie(default=None, alias=NOMBRE_COOKIE)) -> Sesion | None:
    """La sesión de la cookie, o None si no hay o no es válida. Nunca falla."""
    return sesiones.leer(sesion)


def usuario_actual(sesion: Sesion | None = Depends(sesion_actual)) -> Usuario:
    """El usuario con sesión válida. 401 si no hay sesión o ya no sirve."""
    if sesion is None:
        raise HTTPException(status_code=401, detail="Inicia sesión para continuar")
    usuario = buscar_usuario(sesion.usuario)
    # Si el usuario desapareció o cambió su contraseña, la sesión vieja muere.
    if usuario is None or huella_de(usuario.hash_contrasena) != sesion.huella:
        raise HTTPException(status_code=401, detail="La sesión ya no es válida")
    return usuario


# ---- qué cliente ----------------------------------------------------------

def clientes_visibles(usuario: Usuario) -> list[Cliente]:
    """Los clientes que este usuario puede ver, en el orden del catálogo."""
    return [c for c in CLIENTES.values() if usuario.puede_ver(c.clave)]


def obtener_cliente(
    cliente: str | None = Query(default=None, description="Clave del cliente: hbpo, ficosa"),
    usuario: Usuario = Depends(usuario_actual),
) -> Cliente:
    """El cliente pedido. La separación entre clientes se decide aquí, en el
    servidor: aunque alguien cambie la URL, solo recibe lo que puede ver."""
    if not cliente:
        # Sin ?cliente=: el de siempre (HBPO) o, si no lo puede ver, el primero suyo.
        visibles = clientes_visibles(usuario)
        if not visibles:
            raise HTTPException(status_code=403, detail="No tienes acceso a ningún cliente")
        por_defecto = CLIENTES.get(CLIENTE_POR_DEFECTO)
        return por_defecto if por_defecto in visibles else visibles[0]

    elegido = CLIENTES.get(cliente.strip().lower())
    if elegido is None:
        raise HTTPException(status_code=404, detail="Cliente no configurado")
    if not usuario.puede_ver(elegido.clave):
        raise HTTPException(status_code=403, detail="No tienes acceso a este cliente")
    return elegido


def obtener_vista(
    vista: str | None = Query(default=None, description="Tablero del cliente: inspeccion, ficosa, arnes"),
    cliente: Cliente = Depends(obtener_cliente),
) -> Vista:
    elegida = cliente.vista(vista.strip().lower() if vista else None)
    if elegida is None:
        raise HTTPException(status_code=404, detail="Vista no configurada para este cliente")
    return elegida


# ---- de dónde salen los datos ----------------------------------------------

def obtener_fuente(cliente: Cliente = Depends(obtener_cliente)) -> FuenteGoogleSheets:
    if cliente.sheet_id not in _fuentes:
        _fuentes[cliente.sheet_id] = FuenteGoogleSheets(
            sheet_id=cliente.sheet_id,
            credenciales=config.credenciales,
            cache_segundos=config.cache_segundos,
        )
    return _fuentes[cliente.sheet_id]
