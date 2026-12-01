"""Varios clientes: cada quien ve solo lo suyo (Fase 5)."""

import pytest
from fastapi.testclient import TestClient

from app import dependencias
from app.clientes import CLIENTES
from app.config import config as CONFIG
from app.dependencias import obtener_fuente, usuario_actual
from app.main import app
from app.usuarios import ROL_ADMIN, ROL_CLIENTE, Usuario

HBPO = [{"ID": "a1", "FECHA": "6/10/2026", "TURNO": "1ro", "HORA": "8:00:00",
         "NUMERO DE PARTE": "P8MB863242K BDE", "PIEZAS INSP.": "14", "PIEZAS NOK": "2"}]
FICOSA = [{"FECHA": "4/11/2026", "TURNO": "2°", "HORA": "16:18:00", "N° DE PARTE": "8MB 857 410 G  9B9",
           "STATUS": "NOK", "ISSUE": "RAYON"}] * 3
ARNES = [{"FECHA": "16/4/2026", "TURNO": "1°", "HORA": "6:48:46 a.m.", "PKN": "1",
          "STATUS": "OK RETRABAJO", "LADO": "RH"}]


class Falsa:
    """Una fuente por Sheet, sin Google: responde según la pestaña."""

    def __init__(self, cliente):
        self.cliente = cliente

    def leer_tabla(self, pestana):
        if self.cliente.clave == "hbpo":
            return [] if "Defecto" in pestana else HBPO
        return {"Ficosa": FICOSA, "Arnes": ARNES}[pestana]

    def refrescar(self, minimo):
        pass


ADMIN = Usuario("admin", "x", ROL_ADMIN)
USUARIO_FICOSA = Usuario("ficosa", "x", ROL_CLIENTE, ("ficosa",))
USUARIO_HBPO = Usuario("hbpo", "x", ROL_CLIENTE, ("hbpo",))
SIN_CLIENTES = Usuario("nadie", "x", ROL_CLIENTE, ())


@pytest.fixture
def como():
    """como(usuario) -> TestClient con esa sesión y fuentes falsas."""
    def _como(usuario):
        app.dependency_overrides[usuario_actual] = lambda: usuario
        app.dependency_overrides[obtener_fuente] = lambda cliente=dependencias.Depends(
            dependencias.obtener_cliente): Falsa(cliente)
        return TestClient(app)
    yield _como
    app.dependency_overrides.clear()


def test_admin_ve_los_dos_clientes(como):
    lista = como(ADMIN).get("/api/clientes").json()
    assert [c["clave"] for c in lista] == ["hbpo", "ficosa"]
    assert all(v["excel"] is True for c in lista for v in c["vistas"])
    assert [v["clave"] for v in lista[1]["vistas"]] == ["ficosa", "arnes"]


def test_admin_sin_parametros_sigue_viendo_hbpo(como):
    paquete = como(ADMIN).get("/api/datos").json()
    assert paquete["cliente"] == "HBPO"
    assert paquete["clave_cliente"] == "hbpo"
    assert paquete["vista"] == "inspeccion"
    assert paquete["total_registros"] == 1


def test_admin_puede_ver_ficosa_y_arnes(como):
    c = como(ADMIN)
    ficosa = c.get("/api/datos?cliente=ficosa").json()
    assert (ficosa["cliente"], ficosa["vista"], ficosa["total_registros"]) == ("Ficosa", "ficosa", 3)
    assert sum(f["nok"] for f in ficosa["filas"]) == 3
    arnes = c.get("/api/datos?cliente=ficosa&vista=arnes").json()
    assert (arnes["vista"], arnes["filas"][0]["status"]) == ("arnes", "OK RETRABAJO")


def test_usuario_de_ficosa_solo_ve_ficosa(como):
    c = como(USUARIO_FICOSA)
    assert [x["clave"] for x in c.get("/api/clientes").json()] == ["ficosa"]
    # Sin ?cliente= recibe lo suyo, no HBPO.
    assert c.get("/api/datos").json()["cliente"] == "Ficosa"
    # Aunque cambie la URL, el servidor no le da HBPO.
    for url in ("/api/datos?cliente=hbpo", "/api/datos?cliente=HBPO",
                "/api/excel?cliente=hbpo&desde=2026-10-06&hasta=2026-10-06"):
        res = c.get(url)
        assert res.status_code == 403, url
        assert "a1" not in res.text


def test_usuario_de_hbpo_no_ve_ficosa(como):
    c = como(USUARIO_HBPO)
    assert c.get("/api/datos?cliente=ficosa").status_code == 403
    assert c.get("/api/datos?cliente=ficosa&vista=arnes").status_code == 403
    assert c.get("/api/datos").json()["cliente"] == "HBPO"


def test_usuario_sin_clientes(como):
    c = como(SIN_CLIENTES)
    assert c.get("/api/clientes").json() == []
    assert c.get("/api/datos").status_code == 403


def test_cliente_o_vista_inexistentes(como):
    c = como(ADMIN)
    assert c.get("/api/datos?cliente=grammer").status_code == 404
    assert c.get("/api/datos?cliente=ficosa&vista=inspeccion").status_code == 404
    assert c.get("/api/datos?cliente=hbpo&vista=arnes").status_code == 404


def _libro(res):
    from io import BytesIO
    from openpyxl import load_workbook
    return load_workbook(BytesIO(res.content))


def test_excel_de_ficosa_con_el_formato_estandar(como):
    res = como(ADMIN).get("/api/excel?cliente=ficosa&desde=2026-11-04&hasta=2026-11-04")
    assert res.status_code == 200
    assert 'filename="inspeccion_ficosa_2026-11-04.xlsx"' in res.headers["content-disposition"]
    libro = _libro(res)
    assert libro.sheetnames == ["Ficosa", "Resumen"]
    hoja = libro["Ficosa"]
    encabezado = [c.value for c in hoja[1]]
    assert encabezado[:7] == ["FECHA", "HORA", "TURNO", "NUMERO DE PARTE", "CANTIDAD INSPECCIONADA",
                              "FECHA DE PRODUCCION", "SERIAL"]
    assert "RAYÓN" in encabezado and encabezado[-5:] == [
        "CANTIDAD DE PIEZAS INSPECCIONADAS", "SCRAP", "%SCRAP", "TOTAL DE PIEZAS OK", "COMENTARIOS"]
    fila = dict(zip(encabezado, [c.value for c in hoja[2]]))
    assert (fila["NUMERO DE PARTE"], fila["CANTIDAD INSPECCIONADA"], fila["RAYÓN"], fila["SCRAP"]) == (
        "8MB857410G9B9", 1, 1, 1)
    total = dict(zip(encabezado, [c.value for c in hoja[5]]))
    assert (total["FECHA"], total["SCRAP"], total["TOTAL DE PIEZAS OK"]) == ("Total", 3, 0)
    assert libro["Resumen"]["B6"].value == "Contenedores inspeccionados"


def test_excel_de_arnes_retrabajo_por_lado(como):
    res = como(ADMIN).get("/api/excel?cliente=ficosa&vista=arnes&desde=2026-04-16&hasta=2026-04-16")
    assert res.status_code == 200
    assert 'filename="inspeccion_ficosa_arnes_2026-04-16.xlsx"' in res.headers["content-disposition"]
    libro = _libro(res)
    assert libro.sheetnames == ["Arnés", "Resumen"]
    hoja = libro["Arnés"]
    encabezado = [c.value for c in hoja[1]]
    assert "RETRABAJO RH" in encabezado
    fila = dict(zip(encabezado, [c.value for c in hoja[2]]))
    assert (fila["SERIAL"], fila["RETRABAJO RH"], fila["SCRAP"], fila["TOTAL DE PIEZAS OK"]) == ("1", 1, 0, 1)
    assert libro["Resumen"]["B6"].value == "Arneses inspeccionados"
    assert libro["Resumen"]["E11"].value == "Retrabajo RH"
    # Filtros del tablero: lado y PKN.
    c = como(ADMIN)
    base = "/api/excel?cliente=ficosa&vista=arnes&desde=2026-04-16&hasta=2026-04-16"
    assert _libro(c.get(base + "&defecto=RH"))["Arnés"].max_row == 3
    assert _libro(c.get(base + "&parte=999"))["Arnés"].max_row == 2   # solo encabezado y Total


def test_clientes_sin_sesion_da_401():
    with TestClient(app) as c:
        assert c.get("/api/clientes").status_code == 401


def test_cada_sheet_tiene_su_propia_fuente_y_cache():
    hbpo = obtener_fuente(CLIENTES["hbpo"])
    ficosa = obtener_fuente(CLIENTES["ficosa"])
    assert hbpo is not ficosa
    assert hbpo.sheet_id != ficosa.sheet_id
    assert obtener_fuente(CLIENTES["ficosa"]) is ficosa


def test_respuestas_grandes_van_comprimidas(como):
    global FICOSA
    original = FICOSA
    FICOSA = original * 500
    try:
        res = como(ADMIN).get("/api/datos?cliente=ficosa", headers={"Accept-Encoding": "gzip"})
    finally:
        FICOSA = original
    assert res.status_code == 200
    assert res.headers.get("content-encoding") == "gzip"


def test_excel_con_demasiados_registros_explica_el_limite(como, monkeypatch):
    monkeypatch.setattr(CONFIG, "excel_max_filas", 2)
    res = como(ADMIN).get("/api/excel?cliente=ficosa&desde=2026-11-04&hasta=2026-11-04")
    assert res.status_code == 400
    assert "máximo" in res.json()["detail"]
