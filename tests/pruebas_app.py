"""Pruebas automáticas de la aplicación.

Lanza muchas combinaciones de respuestas (objetivo, comidas, días, dieta, alergias
y alimentos que no gustan) y comprueba que la compra propuesta cumple las reglas:

  1. Alérgenos: ningún producto contiene (ni puede contener trazas de) un alérgeno
     excluido, y todos tienen información de ingredientes.
  2. Dieta: todos los productos son aptos para la dieta elegida.
  3. Alimentos que no gustan: ningún producto los lleva en el nombre.
  4. Meta: en objetivos de calorías, las kcal al día quedan entre el 90 % y el 110 %
     de la meta; en objetivos de proteína, la compra cubre al menos el 95 %.
  5. Proteína estimada por el modelo: solo aparece en objetivos de proteína.

Uso, desde la carpeta del repositorio:
    python tests/pruebas_app.py

Guarda el detalle en resultados/pruebas_app.csv.
"""
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import servidor  # noqa: E402

cliente = servidor.app.test_client()
_p = servidor.PRODUCTOS.dropna(subset=["product_id"]).copy()
_p["product_id"] = _p["product_id"].astype(float).astype(int)
DATOS = _p.drop_duplicates("product_id").set_index("product_id")
OBJ_PROTEINA = ("alta_proteina", "ganar_musculo")
OBJ_CALORIAS = ("deficit", "baja_grasa", "mantener")
METAS = {"alta_proteina": 140, "ganar_musculo": 150, "deficit": 1800,
         "baja_grasa": 2000, "mantener": 2200, "sano": None}

casos = []


def caso(nombre, objetivo, comidas=4, dias=7, dieta=None, alergias=(), otras=(), no_gustan=()):
    casos.append(dict(caso=nombre, objetivo=objetivo, meta=METAS[objetivo], comidas=comidas,
                      dias=dias, dieta=dieta, alergias=list(alergias),
                      alergias_otras=list(otras), no_gustan=list(no_gustan)))


# sin exclusiones: todos los objetivos y las tres opciones de comidas
for o in METAS:
    for c in (3, 4, 5):
        caso("sin exclusiones", o, comidas=c)
for d in (3, 14):
    for o in ("alta_proteina", "deficit"):
        caso("otros días de compra", o, dias=d)
# dietas
for dieta in ("vegano", "vegetariano", "pescetariano", "flexitariano"):
    for o in ("alta_proteina", "deficit", "mantener", "sano"):
        caso("dieta " + dieta, o, dieta=dieta)
# cada alergia por separado
for a in ("gluten", "lactosa", "frutos_secos", "cacahuete", "huevo", "soja",
          "pescado_marisco", "sesamo", "mostaza"):
    for o in ("alta_proteina", "deficit"):
        caso("alergia " + a, o, alergias=[a])
# combinaciones
caso("vegano + gluten + soja", "alta_proteina", dieta="vegano", alergias=["gluten", "soja"])
caso("vegano + frutos secos + soja", "deficit", dieta="vegano", alergias=["frutos_secos", "soja"])
caso("lactosa + huevo + pescado", "alta_proteina", alergias=["lactosa", "huevo", "pescado_marisco"])
caso("lactosa + gluten", "mantener", alergias=["lactosa", "gluten"])
caso("alergia escrita a mano (kiwi)", "alta_proteina", otras=["kiwi"])
# alimentos que no gustan
caso("no gustan pescado y coliflor", "alta_proteina", no_gustan=["pescado", "coliflor"])
caso("no gustan atún y pimiento", "deficit", no_gustan=["atun", "pimiento"])
caso("no gustan pollo", "ganar_musculo", no_gustan=["pollo"])


def comprobar(c):
    r = cliente.post("/api/compra", json=c)
    d = r.get_json()
    prods = [p for g in d["grupos"] for p in g["productos"]]
    fila = {k: c[k] for k in ("caso", "objetivo", "meta", "comidas", "dias", "dieta")}
    fila["alergias"] = "|".join(c["alergias"] + c["alergias_otras"])
    fila["no_gustan"] = "|".join(c["no_gustan"])
    fila.update(productos=len(prods), total=d["total"], kcal_dia=d["kcal_dia"], cobertura=d["cobertura"],
                avisos=" / ".join(d["avisos"]))

    # 1. alérgenos
    prohibidos = set()
    for a in c["alergias"]:
        prohibidos.update(servidor.ALERGENOS_OPCIONES[a])
    ok = True
    if c["alergias"] or c["alergias_otras"]:
        for p in prods:
            f = DATOS.loc[p["id"]]
            presentes = set(str(f["alergenos"]).split("|")) | set(str(f["trazas"]).split("|"))
            if not f["info_ingredientes"] or (presentes & prohibidos):
                ok = False
    fila["ok_alergenos"] = ok
    # 2. dieta
    col = {"vegano": "apto_vegano", "vegetariano": "apto_vegetariano", "pescetariano": "apto_pescetariano"}.get(c["dieta"])
    fila["ok_dieta"] = all(DATOS.loc[p["id"], col] == "si" for p in prods) if col else True
    # 3. no gustan
    palabras = [servidor.sin_tildes(x).lower() for x in c["no_gustan"] + c["alergias_otras"]]
    fila["ok_no_gustan"] = not any(w in servidor.sin_tildes(p["nombre"]).lower() for p in prods for w in palabras)
    # 4. meta
    if c["objetivo"] in OBJ_PROTEINA:
        fila["ok_meta"] = d["cobertura"] >= 95
    elif c["objetivo"] in OBJ_CALORIAS:
        fila["ok_meta"] = 0.9 * c["meta"] <= d["kcal_dia"] <= 1.1 * c["meta"]
    else:
        fila["ok_meta"] = len(prods) > 0
    # 5. estimados del modelo
    modelo = [p for p in prods if p["metodo"] == "modelo"]
    fila["productos_modelo"] = len(modelo)
    fila["ok_estimados"] = (c["objetivo"] in OBJ_PROTEINA) or not modelo
    fila["ok_global"] = all(fila[k] for k in ("ok_alergenos", "ok_dieta", "ok_no_gustan", "ok_meta", "ok_estimados"))
    return fila


filas = [comprobar(c) for c in casos]
res = pd.DataFrame(filas)
(RAIZ / "resultados").mkdir(exist_ok=True)
res.to_csv(RAIZ / "resultados/pruebas_app.csv", index=False)

print("Combinaciones probadas:", len(res))
for k, texto in (("ok_alergenos", "sin alérgenos excluidos"), ("ok_dieta", "dieta respetada"),
                 ("ok_no_gustan", "sin alimentos que no gustan"), ("ok_meta", "meta cumplida"),
                 ("ok_estimados", "estimados del modelo solo en proteína")):
    print("  %-40s %d de %d" % (texto, res[k].sum(), len(res)))
print("  %-40s %d de %d" % ("todo correcto", res["ok_global"].sum(), len(res)))
fallos = res[~res["ok_global"]]
if len(fallos):
    print("\nCombinaciones que no cumplen alguna regla:")
    print(fallos[["caso", "objetivo", "kcal_dia", "cobertura", "ok_alergenos", "ok_dieta",
                  "ok_no_gustan", "ok_meta", "ok_estimados"]].to_string(index=False))
