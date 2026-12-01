"""De dónde salen los usuarios.

Dos lugares:
    1. El administrador, en variables de entorno (ADMIN_USUARIO y ADMIN_HASH).
       Ve todos los clientes. Es el de siempre y no cambia.
    2. Los usuarios de cliente, en un archivo JSON secreto (USUARIOS_ARCHIVO).
       En tu máquina: backend/usuarios.json (en .gitignore). En Render: un
       Secret File llamado usuarios.json. Cada uno ve solo sus clientes.

Formato del archivo (ver backend/usuarios.ejemplo.json):
    {"usuarios": [
        {"usuario": "ficosa", "rol": "cliente", "clientes": ["ficosa"],
         "hash": "$argon2id$..."}
    ]}

El hash sale de `python backend/scripts/crear_hash.py --usuario ficosa
--cliente ficosa`; la contraseña nunca se escribe en ningún archivo.

El archivo se vuelve a leer solo si cambió. Quitar a alguien del archivo (o
cambiar su contraseña) cierra sus sesiones en la siguiente petición.

El resto del backend solo llama a `buscar_usuario(nombre)`; cuando haya base
de datos, se reescribe este archivo y nada más cambia.
"""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from app.config import config

ROL_ADMIN = "admin"
ROL_CLIENTE = "cliente"
ROLES = (ROL_ADMIN, ROL_CLIENTE)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Usuario:
    nombre: str
    hash_contrasena: str
    rol: str
    clientes: tuple[str, ...] = field(default_factory=tuple)  # claves de clientes.py

    def puede_ver(self, clave_cliente: str) -> bool:
        return self.rol == ROL_ADMIN or clave_cliente in self.clientes


# ---- archivo de usuarios -----------------------------------------------------

# Copia en memoria: (ruta, fecha de modificación) -> usuarios por nombre.
_cache: dict = {"llave": None, "usuarios": {}}


def _leer_archivo(ruta: Path) -> dict[str, Usuario]:
    """Lee y valida el archivo. Las entradas con errores se ignoran (con aviso
    en el log) para que un error de dedo no deje fuera a todos los demás."""
    from app.clientes import CLIENTES
    from app.seguridad.contrasenas import es_hash_valido

    try:
        # utf-8-sig: el Bloc de notas de Windows a veces agrega una marca (BOM) al inicio.
        contenido = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        log.error("No se pudo leer %s: %s", ruta, error)
        return {}

    entradas = contenido.get("usuarios", []) if isinstance(contenido, dict) else []
    usuarios: dict[str, Usuario] = {}
    for n, entrada in enumerate(entradas, start=1):
        if not isinstance(entrada, dict):
            log.warning("usuarios.json, entrada %d: no es un objeto; se ignora", n)
            continue
        nombre = str(entrada.get("usuario", "")).strip()
        rol = str(entrada.get("rol", ROL_CLIENTE)).strip()
        hash_ = str(entrada.get("hash", "")).strip()
        clientes = tuple(str(c).strip().lower() for c in entrada.get("clientes", []))

        problema = None
        if not nombre:
            problema = "falta 'usuario'"
        elif nombre == config.admin_usuario or nombre in usuarios:
            problema = "nombre repetido"
        elif rol not in ROLES:
            problema = f"rol desconocido {rol!r}"
        elif not es_hash_valido(hash_):
            problema = "'hash' no es un hash Argon2id (usa crear_hash.py)"
        elif rol == ROL_CLIENTE and not clientes:
            problema = "un usuario de cliente necesita al menos un cliente"
        elif desconocidos := [c for c in clientes if c not in CLIENTES]:
            problema = f"clientes que no existen: {desconocidos}"
        if problema:
            log.warning("usuarios.json, entrada %d (%r): %s; se ignora", n, nombre, problema)
            continue

        usuarios[nombre] = Usuario(nombre=nombre, hash_contrasena=hash_, rol=rol, clientes=clientes)
    return usuarios


def usuarios_del_archivo() -> dict[str, Usuario]:
    ruta = config.usuarios_archivo
    try:
        llave = (str(ruta), ruta.stat().st_mtime_ns)
    except OSError:
        return {}  # sin archivo: solo existe el administrador
    if _cache["llave"] != llave:
        _cache["usuarios"] = _leer_archivo(ruta)
        _cache["llave"] = llave
    return _cache["usuarios"]


# ---- búsqueda ----------------------------------------------------------------

def buscar_usuario(nombre: str) -> Usuario | None:
    # Comparación exacta: "Admin" y "admin" son usuarios distintos.
    nombre = (nombre or "").strip()
    if not nombre:
        return None
    if config.admin_usuario and config.admin_hash and nombre == config.admin_usuario:
        return Usuario(nombre=nombre, hash_contrasena=config.admin_hash, rol=ROL_ADMIN)
    return usuarios_del_archivo().get(nombre)
