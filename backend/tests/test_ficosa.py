"""Limpieza de Ficosa: filas parecidas a las reales de la hoja (2026-11-30)."""

import pytest

from app.servicios.ficosa import (
    construir_paquete_arnes,
    construir_paquete_ficosa,
    estandarizar_parte_ficosa,
    hora_24,
    limpiar_defectos,
    normalizar_turno,
)

QR = "KLT20_2844_2613539160_ 8MC 857 410 C  9B9_0000339974_0000013946"


def fila_ficosa(**cambios):
    fila = {"FECHA": "4/11/2026", "TURNO": "2°", "HORA": "16:18:00", "SCAN QR": QR,
            "PKN": "2613539160", "SECUENCIA": "", "N° DE PARTE": " 8MC 857 410 C  9B9",
            "STATUS": "", "ISSUE": "", "LADO": "", "COMENTARIOS": ""}
    fila.update(cambios)
    return fila


@pytest.mark.parametrize("crudo, esperado", [
    ("1°", "1ro"), ("2°", "2do"), ("3°", "3ro"), ("3º", "3ro"), (" 1ro ", "1ro"), ("", ""),
])
def test_turnos(crudo, esperado):
    assert normalizar_turno(crudo) == esperado


@pytest.mark.parametrize("crudo, esperado", [
    ("6:47:43 a.m.", "06:47:43"),
    ("12:09:34 p.m.", "12:09:34"),
    ("1:05:00 p.m.", "13:05:00"),
    ("12:30:00 a.m.", "00:30:00"),
    ("11:59:59 p. m.", "23:59:59"),
    ("16:18:00", "16:18:00"),
    ("", ""),
])
def test_hora_24(crudo, esperado):
    assert hora_24(crudo) == esperado


@pytest.mark.parametrize("crudo, esperado", [
    ("8MB 857 410 G  9B9", "8MB857410G9B9"),
    (" 8MC 857 410 C  9B9", "8MC857410C9B9"),
    ("8MB 857 410    9B9", "8MB8574109B9"),
    ("8MB857410G9B9", "8MB857410G9B9"),
    ("8MB 875 410 L 9B9", "8MB857410L9B9"),   # corrección: 875 -> 857
    ("8MB857538AY9T", "8MB857538AY9T"),
])
def test_partes(crudo, esperado):
    assert estandarizar_parte_ficosa(crudo) == esperado


def test_parte_vacia_se_toma_del_qr():
    assert estandarizar_parte_ficosa("", QR) == "8MC857410C9B9"
    assert estandarizar_parte_ficosa("", "QR raro") == "SIN PARTE"
    assert estandarizar_parte_ficosa("", "") == "SIN PARTE"


@pytest.mark.parametrize("crudo, esperado", [
    ("RAYON", ["RAYÓN"]),
    ("Piel de naranja", ["PIEL DE NARANJA"]),
    ("piel de Naranja", ["PIEL DE NARANJA"]),
    ("piel naranja", ["PIEL DE NARANJA"]),
    ("crater", ["CRÁTER"]),
    ("Contamidado cabello", ["CONTAMINADO CABELLO"]),
    ("HERVIDO , Piel de Naranja", ["HERVIDO", "PIEL DE NARANJA"]),
    ("RAYON , ESTRUCTURA", ["RAYÓN", "ESTRUCTURA"]),
    ("", []),
])
def test_defectos(crudo, esperado):
    assert limpiar_defectos(crudo) == esperado


def test_las_21_variantes_reales_quedan_en_10_defectos():
    reales = ["RAYON", "MARCA DE FOAM", "ESTRUCTURA", "GRUMO", "Piel de naranja",
              "Piel de Naranja", "piel de naranja", "Estructura", "piel de Naranja", "GOLPE",
              "HERVIDO", "Hervido", "piel naranja", "crater", "Contamidado cabello",
              "estructura", "RAYON , ESTRUCTURA", "HERVIDO , Piel de naranja",
              "HERVIDO , Piel de Naranja", "Hervido , Piel de Naranja"]
    unicos = {d for r in reales for d in limpiar_defectos(r)}
    assert unicos == {"RAYÓN", "MARCA DE FOAM", "ESTRUCTURA", "GRUMO", "PIEL DE NARANJA",
                      "GOLPE", "HERVIDO", "CRÁTER", "CONTAMINADO CABELLO"}


def test_status_vacio_y_ok_cuentan_como_ok_y_nok_como_nok():
    paquete = construir_paquete_ficosa([
        fila_ficosa(STATUS=""), fila_ficosa(STATUS="OK"),
        fila_ficosa(STATUS="NOK", ISSUE="RAYON , ESTRUCTURA"),
    ])
    filas = paquete["filas"]
    assert [r["status"] for r in filas] == ["OK", "OK", "NOK"]
    assert sum(r["insp"] for r in filas) == 3
    assert sum(r["ok"] for r in filas) == 2
    assert sum(r["nok"] for r in filas) == 1
    assert filas[2]["defectos"] == [
        {"defecto": "RAYÓN", "cantidad": 1, "texto": ""},
        {"defecto": "ESTRUCTURA", "cantidad": 1, "texto": ""}]
    assert paquete["defectos"] == ["ESTRUCTURA", "RAYÓN"]
    assert paquete["unidad"] == "contenedor"
    assert paquete["vista"] == "ficosa"


def test_ficosa_registro_limpio():
    r = construir_paquete_ficosa([fila_ficosa(LADO="Rh")])["filas"][0]
    assert r["fecha"] == "2026-11-04"
    assert r["turno"] == "2do"
    assert r["parte"] == "8MC857410C9B9"
    assert r["pkn"] == "2613539160"
    assert r["lado"] == "RH"


def test_columna_de_parte_con_otro_simbolo():
    fila = fila_ficosa()
    fila["Nº DE PARTE"] = fila.pop("N° DE PARTE")
    assert construir_paquete_ficosa([fila])["filas"][0]["parte"] == "8MC857410C9B9"


def test_dia_de_produccion_y_hora_vacia():
    paquete = construir_paquete_ficosa([
        fila_ficosa(FECHA="5/11/2026", TURNO="3°", HORA="2:30:00"),
        fila_ficosa(FECHA="5/11/2026", TURNO="3°", HORA=""),
    ])
    dias = sorted(r["dia_produccion"] for r in paquete["filas"])
    # Con hora: antes de las 6:00 cuenta para el día anterior.
    # Sin hora: se queda con la FECHA tal como viene.
    assert dias == ["2026-11-04", "2026-11-05"]


def test_filas_sin_fecha_se_descartan():
    paquete = construir_paquete_ficosa([fila_ficosa(), fila_ficosa(FECHA="")])
    assert paquete["total_registros"] == 1
    assert paquete["descartados"] == 1


def test_arnes():
    paquete = construir_paquete_arnes([
        {"FECHA": "16/4/2026", "TURNO": "1°", "HORA": "6:48:46 a.m.", "PKN": "63202616537744",
         "STATUS": "OK RETRABAJO", "LADO": "RH", "COMENTARIOS": "producción lo coloco mal"},
        {"FECHA": "16/4/2026", "TURNO": "1°", "HORA": "6:47:43 a.m.", "PKN": "63202616538420",
         "STATUS": "", "LADO": "", "COMENTARIOS": ""},
        {"FECHA": "17/4/2026", "TURNO": "3°", "HORA": "1:15:00 a.m.", "PKN": "1",
         "STATUS": "", "LADO": "RH/LH", "COMENTARIOS": ""},
    ])
    filas = paquete["filas"]
    # Ordenado por hora ya convertida a 24 horas.
    assert [r["hora"] for r in filas] == ["06:47:43", "06:48:46", "01:15:00"]
    assert [r["status"] for r in filas] == ["OK", "OK RETRABAJO", "OK"]
    assert sum(r["retrabajo"] for r in filas) == 1
    assert sum(r["ok"] for r in filas) == 3
    assert filas[2]["dia_produccion"] == "2026-04-16"   # 3er turno de madrugada
    assert paquete["lados"] == ["RH", "RH/LH"]
    assert paquete["vista"] == "arnes"
