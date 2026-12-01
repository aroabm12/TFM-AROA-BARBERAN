"""Prepara la tabla de productos que usa la aplicación.

Parte de la tabla Gold del MVP (data/gold/productos_mvp.csv) y le añade los
productos sin datos nutricionales cuya proteína estimó el modelo de Machine
Learning de la entrega 3 (solo las estimaciones marcadas como fiables).

Resultado: data/app/productos_mvp.csv

Uso, desde la carpeta del repositorio:
    python scripts/preparar_datos_app.py
"""
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent

mvp = pd.read_csv(RAIZ / "data/gold/productos_mvp.csv")
# los productos sin datos nutricionales no llegan al Gold: sus datos de catálogo están en Silver
ampliado = pd.read_csv(RAIZ / "data/silver/productos_silver_ampliado.csv")
est = pd.read_csv(RAIZ / "data/gold/estimaciones_proteina_por_estado.csv")

# solo estimaciones con valor y fiables
est = est[est["proteina_estimada"].notna() & (est["fiable"] == True)]
est = est[~est["product_id"].isin(mvp["product_id"])]

columnas = ["product_id", "ean", "nombre", "categoria_id", "grupo", "formato", "estado",
            "precio_unidad", "precio_referencia", "precio_kg", "tamano_envase"]
nuevos = ampliado[ampliado["product_id"].isin(est["product_id"])][columnas].copy()
nuevos = nuevos.merge(
    est[["product_id", "proteina_estimada", "rango_bajo", "rango_alto"]], on="product_id")

nuevos["proteina_100g"] = nuevos["proteina_estimada"]
nuevos["proteina_rango_bajo"] = nuevos["rango_bajo"]
nuevos["proteina_rango_alto"] = nuevos["rango_alto"]
nuevos = nuevos.drop(columns=["proteina_estimada", "rango_bajo", "rango_alto"])
nuevos["fuente_nutricional"] = "estimacion_modelo"
nuevos["estado_calidad"] = "estimado"
# sin ingredientes: no se ofrecen a quien declara alergias
nuevos["info_ingredientes"] = False
nuevos["alergenos"] = ""
nuevos["trazas"] = ""

mvp["proteina_rango_bajo"] = float("nan")
mvp["proteina_rango_alto"] = float("nan")

salida = pd.concat([mvp, nuevos], ignore_index=True)
(RAIZ / "data/app").mkdir(exist_ok=True)
salida.to_csv(RAIZ / "data/app/productos_mvp.csv", index=False)

print("Productos del MVP:", len(mvp))
print("Productos con proteína estimada por el modelo añadidos:", len(nuevos))
print("Total en data/app/productos_mvp.csv:", len(salida))
