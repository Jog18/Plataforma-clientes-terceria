"""Usuarios por cliente desde usuarios.json (Fase 5, paso C)."""

import json
import logging
import os

import pytest
from fastapi.testclient import TestClient

CONTRASENA = "contraseña-ficosa-123"


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    """Archivo de usuarios temporal y el admin de prueba, sin tocar tu .env."""
    # Importar aquí: test_login recarga los módulos de app.
    from app import dependencias
    from app.config import config
    from app.seguridad.contrasenas import generar_hash

    archivo = tmp_path / "usuarios.json"
    monkeypatch.setattr(config, "usuarios_archivo", archivo)
    monkeypatch.setattr(config, "admin_usuario", "admin")
    monkeypatch.setattr(config, "admin_hash", generar_hash("contraseña-admin-123"))
    dependencias.intentos.limpiar("ip:testclient")
    hash_ = generar_hash(CONTRASENA)

    def escribir(usuarios):
        archivo.write_text(json.dumps({"usuarios": usuarios}), encoding="utf-8")
        # Que la fecha de modificación cambie aunque se escriba muy seguido.
        os.utime(archivo, ns=(os.stat(archivo).st_atime_ns, os.stat(archivo).st_mtime_ns + 10**9))

    escribir([{"usuario": "ficosa", "rol": "cliente", "clientes": ["ficosa"], "hash": hash_}])
    return escribir, hash_


def test_sin_archivo_solo_existe_el_admin(entorno, tmp_path, monkeypatch):
    from app.config import config
    from app.usuarios import buscar_usuario
    monkeypatch.setattr(config, "usuarios_archivo", tmp_path / "no-existe.json")
    assert buscar_usuario("ficosa") is None
    assert buscar_usuario("admin").rol == "admin"


def test_usuario_de_cliente_desde_el_archivo(entorno):
    from app.usuarios import buscar_usuario
    u = buscar_usuario("ficosa")
    assert (u.rol, u.clientes) == ("cliente", ("ficosa",))
    assert u.puede_ver("ficosa") and not u.puede_ver("hbpo")
    assert buscar_usuario("Ficosa") is None   # mayúsculas cuentan


def test_entradas_con_errores_se_ignoran_sin_tumbar_las_demas(entorno, caplog):
    from app.usuarios import buscar_usuario
    escribir, hash_ = entorno
    escribir([
        {"usuario": "bueno", "rol": "cliente", "clientes": ["hbpo"], "hash": hash_},
        {"usuario": "sinhash", "rol": "cliente", "clientes": ["hbpo"], "hash": "1234"},
        {"usuario": "sincliente", "rol": "cliente", "clientes": [], "hash": hash_},
        {"usuario": "inventado", "rol": "cliente", "clientes": ["grammer"], "hash": hash_},
        {"usuario": "jefe", "rol": "superusuario", "clientes": ["hbpo"], "hash": hash_},
        {"usuario": "admin", "rol": "cliente", "clientes": ["hbpo"], "hash": hash_},
        "texto suelto",
    ])
    with caplog.at_level(logging.WARNING):
        assert buscar_usuario("bueno") is not None
    for nombre in ("sinhash", "sincliente", "inventado", "jefe"):
        assert buscar_usuario(nombre) is None, nombre
    # El admin de las variables de entorno no se puede suplantar desde el archivo.
    assert buscar_usuario("admin").rol == "admin"
    assert len([r for r in caplog.records if "se ignora" in r.message]) == 6


def test_archivo_roto_no_deja_entrar_a_nadie_del_archivo(entorno):
    from app.config import config
    from app.usuarios import buscar_usuario
    config.usuarios_archivo.write_text("{ esto no es json", encoding="utf-8")
    os.utime(config.usuarios_archivo, ns=(1, 10**18))
    assert buscar_usuario("ficosa") is None
    assert buscar_usuario("admin") is not None


def test_login_del_usuario_de_ficosa_y_separacion(entorno):
    from app.main import app
    with TestClient(app) as c:
        r = c.post("/api/login", json={"usuario": "ficosa", "contrasena": CONTRASENA})
        assert r.status_code == 200
        assert r.json() == {"usuario": "ficosa", "rol": "cliente"}
        assert [x["clave"] for x in c.get("/api/clientes").json()] == ["ficosa"]
        assert c.get("/api/datos?cliente=hbpo").status_code == 403


def test_quitar_al_usuario_del_archivo_cierra_su_sesion(entorno):
    from app.main import app
    escribir, hash_ = entorno
    with TestClient(app) as c:
        assert c.post("/api/login", json={"usuario": "ficosa", "contrasena": CONTRASENA}).status_code == 200
        assert c.get("/api/yo").status_code == 200
        escribir([])
        assert c.get("/api/yo").status_code == 401


def test_cambiar_su_contrasena_cierra_su_sesion(entorno):
    from app.main import app
    from app.seguridad.contrasenas import generar_hash
    escribir, _ = entorno
    with TestClient(app) as c:
        assert c.post("/api/login", json={"usuario": "ficosa", "contrasena": CONTRASENA}).status_code == 200
        escribir([{"usuario": "ficosa", "rol": "cliente", "clientes": ["ficosa"],
                   "hash": generar_hash("otra-contraseña-456")}])
        assert c.get("/api/yo").status_code == 401


def test_contrasena_incorrecta(entorno):
    from app.main import app
    with TestClient(app) as c:
        r = c.post("/api/login", json={"usuario": "ficosa", "contrasena": "no-es-esta-123"})
        assert r.status_code == 401


def test_el_ejemplo_del_repositorio_es_json_valido():
    from pathlib import Path
    ejemplo = Path(__file__).resolve().parents[1] / "usuarios.ejemplo.json"
    datos = json.loads(ejemplo.read_text(encoding="utf-8"))
    assert [u["clientes"] for u in datos["usuarios"]] == [["ficosa"], ["hbpo"]]


def test_archivo_guardado_con_bom_del_bloc_de_notas(entorno):
    from app.config import config
    from app.usuarios import buscar_usuario
    _, hash_ = entorno
    texto = json.dumps({"usuarios": [{"usuario": "ficosa", "rol": "cliente",
                                      "clientes": ["ficosa"], "hash": hash_}]})
    config.usuarios_archivo.write_text(texto, encoding="utf-8-sig")
    os.utime(config.usuarios_archivo, ns=(1, 2 * 10**18))
    assert buscar_usuario("ficosa") is not None
