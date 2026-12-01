"""Genera los secretos del login sin escribirlos en ningún archivo.

Uso (desde la carpeta raíz del proyecto):

    python backend/scripts/crear_hash.py
        Pide la contraseña del administrador dos veces (no se ve al teclear)
        y muestra su hash Argon2id. Copia la línea ADMIN_HASH=... a tu .env
        y, sin las comillas, al panel Environment de Render.

    python backend/scripts/crear_hash.py --usuario ficosa --cliente ficosa
        Pide la contraseña de un usuario de cliente y muestra la entrada lista
        para pegar en backend/usuarios.json (y en el Secret File de Render).
        --cliente se puede repetir si el usuario ve más de un cliente.

    python backend/scripts/crear_hash.py --secret-key
        Muestra una SECRET_KEY aleatoria para firmar las cookies de sesión.
        Usa una distinta en tu máquina y en Render.

La contraseña nunca se guarda: solo pasa por la memoria de este programa.
"""

import argparse
import getpass
import json
import secrets
import sys
from pathlib import Path

# Para poder importar app.* al correr el script directamente.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.seguridad.contrasenas import LONGITUD_MINIMA, generar_hash  # noqa: E402


def pedir_contrasena(de_quien: str) -> str:
    while True:
        primera = getpass.getpass(f"Contraseña {de_quien}: ")
        if len(primera) < LONGITUD_MINIMA:
            print(f"Debe tener al menos {LONGITUD_MINIMA} caracteres. Intenta de nuevo.\n")
            continue
        if getpass.getpass("Repítela: ") != primera:
            print("No coinciden. Intenta de nuevo.\n")
            continue
        return primera


def main():
    parser = argparse.ArgumentParser(description="Genera hashes y llaves del login.")
    parser.add_argument("--secret-key", action="store_true", help="genera una SECRET_KEY")
    parser.add_argument("--usuario", help="nombre del usuario de cliente")
    parser.add_argument("--cliente", action="append", default=[],
                        help="clave del cliente que puede ver (hbpo, ficosa); se puede repetir")
    args = parser.parse_args()

    if args.secret_key:
        print(f"SECRET_KEY={secrets.token_urlsafe(48)}")
        return

    if args.usuario:
        if not args.cliente:
            parser.error("falta --cliente (por ejemplo: --cliente ficosa)")
        from app.clientes import CLIENTES
        desconocidos = [c for c in args.cliente if c.lower() not in CLIENTES]
        if desconocidos:
            parser.error(f"clientes que no existen: {desconocidos}. Opciones: {list(CLIENTES)}")
        contrasena = pedir_contrasena(f"de {args.usuario}")
        entrada = {
            "usuario": args.usuario.strip(),
            "rol": "cliente",
            "clientes": [c.lower() for c in args.cliente],
            "hash": generar_hash(contrasena),
        }
        print("\nAgrega esta entrada dentro de la lista \"usuarios\" de backend/usuarios.json")
        print("(separada de las demás con una coma):\n")
        print(json.dumps(entrada, ensure_ascii=False))
        return

    contrasena = pedir_contrasena("del administrador")
    print("\nCopia esta línea en tu .env (con las comillas simples):\n")
    print(f"ADMIN_HASH='{generar_hash(contrasena)}'")
    print("\nEn Render pega solo el valor, sin las comillas.")


if __name__ == "__main__":
    main()
