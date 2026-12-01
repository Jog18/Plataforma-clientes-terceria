"""Prueba la limpieza de Ficosa contra la hoja real (solo lectura).

Lee las pestañas "Ficosa" y "Arnes", las pasa por servicios/ficosa.py y
muestra los totales, para comparar con lo que sabes de la operación.

Uso (desde la carpeta raíz del proyecto, con el venv activo):
    PYTHONIOENCODING=utf-8 python backend/scripts/probar_ficosa.py
"""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import config  # noqa: E402
from app.fuentes.gsheets import FuenteGoogleSheets  # noqa: E402
from app.servicios.ficosa import construir_paquete_arnes, construir_paquete_ficosa  # noqa: E402

SHEET_ID_FICOSA = "1_auouPK8njBC0SGT4fOjjfnpQTksP04b3bd7So1R_SU"


def porcentaje(parte: int, total: int) -> str:
    return f"{100 * parte / total:.2f} %" if total else "-"


def main():
    fuente = FuenteGoogleSheets(SHEET_ID_FICOSA, config.credenciales, cache_segundos=0)

    ficosa = construir_paquete_ficosa(fuente.leer_tabla("Ficosa"))
    filas = ficosa["filas"]
    insp = sum(r["insp"] for r in filas)
    nok = sum(r["nok"] for r in filas)
    print("=== Ficosa ===")
    print(f"Registros: {ficosa['total_registros']}  (descartados sin fecha: {ficosa['descartados']})")
    if filas:
        print(f"Días de producción: {filas[0]['dia_produccion']} a {max(r['dia_produccion'] for r in filas)}")
    print(f"Contenedores inspeccionados: {insp}   OK: {insp - nok}   NOK: {nok}   % NOK: {porcentaje(nok, insp)}")
    print("Por turno:", dict(Counter(r["turno"] for r in filas)))
    print("Sin hora (cuentan para la FECHA tal cual):", sum(1 for r in filas if not r["hora"]))
    print("\nPareto de defectos:")
    for defecto, n in Counter(d["defecto"] for r in filas for d in r["defectos"]).most_common():
        print(f"   {n:6d}  {defecto}")
    print(f"\nNúmeros de parte ({len(ficosa['partes'])}):")
    for parte, n in Counter(r["parte"] for r in filas).most_common():
        print(f"   {n:6d}  {parte or '(vacío)'}")

    arnes = construir_paquete_arnes(fuente.leer_tabla("Arnes"))
    filas = arnes["filas"]
    retrabajo = sum(r["retrabajo"] for r in filas)
    print("\n=== Arnes ===")
    print(f"Registros: {arnes['total_registros']}  (descartados sin fecha: {arnes['descartados']})")
    print(f"Arneses inspeccionados: {len(filas)}   Retrabajo OK: {retrabajo}   % retrabajo: {porcentaje(retrabajo, len(filas))}")
    print("Por turno:", dict(Counter(r["turno"] for r in filas)))
    print("Por lado:", dict(Counter(r["lado"] or "(vacío)" for r in filas)))
    print("Horas de ejemplo:", [r["hora"] for r in filas[:3]])


if __name__ == "__main__":
    main()
