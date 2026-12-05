"""Versión de línea de comandos del reporte de un jugador.

    python reporte_jugador.py --resultados resultados --id 7
    python reporte_jugador.py --resultados resultados --id 7,23 --nombre "Pérez"
"""
import argparse
import sys

from futbol.reporte import ETIQUETAS, ErrorReporte, generar_reporte


def main():
    p = argparse.ArgumentParser(description="Reporte de rendimiento de un jugador")
    p.add_argument("--resultados", default="resultados")
    p.add_argument("--id", required=True, help="ID del jugador (o varios separados por comas)")
    p.add_argument("--nombre")
    a = p.parse_args()
    try:
        r, carpeta = generar_reporte(a.resultados, a.id.split(","), a.nombre)
    except ErrorReporte as e:
        sys.exit(str(e))
    print(f"\nReporte de {r['jugador']} (IDs {r['ids']}, equipo {r['equipo']})")
    print("-" * 55)
    for k, etiqueta in ETIQUETAS.items():
        if k in r:
            print(f"  {etiqueta:45s} {r[k]}")
    print(f"\nGráficos en: {carpeta.resolve()}")


if __name__ == "__main__":
    main()
