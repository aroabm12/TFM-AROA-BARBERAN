"""Compra a tu medida: servidor del MVP (Flask).

Lee el Gold del MVP y la tabla de raciones, y propone una compra con reglas
(no usa IA generativa). Se ejecuta con:  python app/servidor.py
"""
import math
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from flask import Flask, jsonify, render_template, request, send_from_directory

RAIZ = Path(__file__).resolve().parent.parent
app = Flask(__name__)

# ---------------------------------------------------------------- datos

ALERGENOS_OPCIONES = {
    "gluten": ["gluten"], "lactosa": ["leche"], "frutos_secos": ["frutos_secos"],
    "cacahuete": ["cacahuete"], "huevo": ["huevo"], "soja": ["soja"],
    "pescado_marisco": ["pescado", "crustaceos", "moluscos"],
    "sesamo": ["sesamo"], "mostaza": ["mostaza"],
}

# Qué categorías de Mercadona usa cada tipo de comida
GRUPOS = {
    "proteina": [38, 37, 40, 42, 47, 44, 31, 34, 32, 77, 121, 122, 48],
    "lacteo": [103, 109, 104, 105, 108, 72, 54, 56, 53],
    "base": [118, 120, 60, 59, 78],
    "verdura": [29, 28, 145],
    "fruta": [27],
    "extra": [133, 126],
}
MACRO = {}
for ids, nombre in [
    ([118, 121, 120, 78, 60, 59, 62], "Legumbres, cereales y pan"),
    ([38, 37, 40, 42, 47, 44, 48, 77, 31, 32, 34, 122], "Carne, pescado y huevos"),
    ([29, 28, 145, 27, 126], "Fruta y verdura"),
    ([103, 109, 104, 105, 108, 72, 54, 56, 53], "Lácteos"),
    ([133, 112], "Despensa"),
]:
    for i in ids:
        MACRO[i] = nombre
ORDEN_MACRO = ["Legumbres, cereales y pan", "Carne, pescado y huevos", "Lácteos",
               "Fruta y verdura", "Despensa"]

PESOS = {  # qué se valora al elegir producto dentro de una categoría, según el objetivo
    "alta_proteina": {"prot_eur": .5, "prot_racion": .3, "precio": -.2},
    "ganar_musculo": {"prot_eur": .4, "prot_racion": .3, "kcal": .1, "precio": -.2},
    "deficit": {"prot_kcal": .5, "kcal": -.3, "prot_eur": .2},
    "baja_grasa": {"grasa": -.6, "prot_eur": .2, "precio": -.2},
    "mantener": {"prot_eur": .3, "fibra": .2, "sal": -.2, "precio": -.3},
    "sano": {"fibra": .3, "sal": -.3, "azucar": -.2, "prot_eur": .2},
}


def sin_tildes(texto):
    texto = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def cargar():
    # la app lee su propia copia de los datos (se sube al repositorio);
    # si no existe, usa la tabla Gold generada por el notebook
    ruta = RAIZ / "data/app/productos_mvp.csv"
    if not ruta.exists():
        ruta = RAIZ / "data/gold/productos_mvp.csv"
    p = pd.read_csv(ruta)
    r = pd.read_csv(RAIZ / "data/manual/raciones_categoria.csv")
    r = r[["categoria_id", "categoria", "racion_g", "racion_texto", "congelable", "consejo"]]
    p = p.merge(r, on="categoria_id", how="left")
    p = p[p["racion_g"].notna()].copy()

    # peso del envase en kg = precio del envase / precio por kg
    p["peso_kg"] = p["precio_unidad"] / p["precio_kg"].where(p["precio_kg"] > 0)
    p = p[p["peso_kg"].between(0.03, 12)].copy()
    p["racs_envase"] = np.maximum(1, np.floor(p["peso_kg"] * 1000 / p["racion_g"]))
    p["precio_racion"] = p["precio_unidad"] / p["racs_envase"]
    p["prot_racion"] = p["proteina_100g"] * p["racion_g"] / 100
    p["kcal_racion"] = p["kcal_100g"] * p["racion_g"] / 100
    p["prot_eur"] = p["prot_racion"] / p["precio_racion"]
    for c in ["alergenos", "trazas", "tipo_referencia", "consejo"]:
        p[c] = p[c].fillna("")
    for c in ["proteina_rango_bajo", "proteina_rango_alto"]:
        if c not in p:
            p[c] = np.nan
    # solo se considera que hay información de ingredientes si está marcado expresamente
    p["info_ingredientes"] = p["info_ingredientes"].astype(str).str.lower().isin(["true", "si", "sí", "1", "1.0"])
    p["buscable"] = (p["nombre"].map(sin_tildes) + " " + p["categoria"].map(sin_tildes))
    # ingredientes de aliño: no se proponen como alimento base de la compra
    aliños = (r"\b(?:limon|limones|lima|limas|ajo|ajos|jengibre|guindilla|guindillas|perejil|albahaca|"
              r"cilantro|hierbabuena|menta|laurel|romero|tomillo|oregano|cebollino|yema|yemas)\b")
    p = p[~p["nombre"].map(sin_tildes).str.lower().str.contains(aliños, regex=True)]
    return p.reset_index(drop=True)


PRODUCTOS = cargar()


# ---------------------------------------------------------------- reglas

def filtrar(datos):
    p = PRODUCTOS
    # los productos con proteína estimada por el modelo no tienen calorías:
    # solo se usan cuando el objetivo se mide en proteína
    if datos.get("objetivo") not in ("alta_proteina", "ganar_musculo"):
        p = p[p["fuente_nutricional"] != "estimacion_modelo"]
    dieta = datos.get("dieta")
    if dieta == "vegano":
        p = p[p["apto_vegano"] == "si"]
    elif dieta == "vegetariano":
        p = p[p["apto_vegetariano"] == "si"]
    elif dieta == "pescetariano":
        p = p[p["apto_pescetariano"] == "si"]

    alergenos = set()
    for a in datos.get("alergias", []):
        alergenos.update(ALERGENOS_OPCIONES.get(a, []))
    if datos.get("alergias") or datos.get("alergias_otras"):
        # sin información de ingredientes no se ofrece
        p = p[p["info_ingredientes"].astype(bool)]
    if alergenos:
        def contiene(fila):
            presentes = set(str(fila["alergenos"]).split("|")) | set(str(fila["trazas"]).split("|"))
            return bool(presentes & alergenos)
        p = p[~p.apply(contiene, axis=1)]

    palabras = [sin_tildes(x).strip() for x in datos.get("no_gustan", []) + datos.get("alergias_otras", [])]
    for w in [w for w in palabras if w]:
        p = p[~p["buscable"].str.contains(w, regex=False)]
    return p


def puntuar(df, objetivo):
    pesos = PESOS.get(objetivo, PESOS["mantener"])
    d = pd.DataFrame(index=df.index)
    d["prot_eur"] = df["prot_eur"]
    d["prot_racion"] = df["prot_racion"]
    d["kcal"] = df["kcal_racion"]
    d["prot_kcal"] = df["prot_racion"] / df["kcal_racion"].replace(0, np.nan)
    d["grasa"] = df["grasa_100g"].fillna(df["grasa_100g"].median())
    d["fibra"] = df["fibra_100g"].fillna(0)
    d["sal"] = df["sal_100g"].fillna(df["sal_100g"].median())
    d["azucar"] = df["azucares_100g"].fillna(df["azucares_100g"].median())
    d["precio"] = df["precio_racion"]
    score = sum(w * d[c].rank(pct=True).fillna(0.5) for c, w in pesos.items() if c in d)
    return score


def objetivo_proteina(datos):
    """Gramos de proteína al día que se quieren cubrir."""
    o = datos["objetivo"]
    meta = float(datos.get("meta") or 0)
    if o in ("alta_proteina", "ganar_musculo"):
        return meta or 140
    kcal = meta or {"deficit": 1800, "baja_grasa": 2000, "mantener": 2200}.get(o, 2000)
    frac = {"deficit": .27, "baja_grasa": .20, "mantener": .17}.get(o, .17)
    return kcal * frac / 4


def raciones_por_dia(datos):
    c, o = int(datos["comidas"]), datos["objetivo"]
    r = {"proteina": 2.0, "lacteo": 1.0 if c == 3 else 2.0, "base": 2.0, "verdura": 2.0,
         "fruta": 1.0 if c == 3 else 2.0, "extra": 1.0 if c == 5 else 0.0}
    if o == "deficit":
        r["base"] = 1.5
    if o == "ganar_musculo":
        r["base"] = 3.0
    return r


def elegir(df, grupo, objetivo):
    """Mejor producto de cada categoría del grupo, de mayor a menor puntuación."""
    d = df[df["categoria_id"].isin(GRUPOS[grupo])].copy()
    if d.empty:
        return []
    d["score"] = puntuar(d, objetivo)
    cats = []
    for cid, g in d.groupby("categoria_id"):
        g = g.sort_values("score", ascending=False)
        cats.append({"cid": cid, "score": g["score"].iloc[0], "prod": g.head(2),
                     "prot": g["prot_racion"].mean()})
    cats.sort(key=lambda x: -x["score"])
    return cats


def repartir(cats, total, k):
    cats = cats[:k]
    if not cats or total <= 0:
        return []
    base, resto = divmod(int(round(total)), len(cats))
    out = []
    for i, c in enumerate(cats):
        out.append((c, base + (1 if i < resto else 0)))
    return out


def construir(datos):
    dias, objetivo = int(datos["dias"]), datos["objetivo"]
    df = filtrar(datos)
    por_dia = raciones_por_dia(datos)
    meta_prot = objetivo_proteina(datos)
    meta_kcal = float(datos.get("meta") or 0) if objetivo in ("deficit", "baja_grasa", "mantener") else 0
    avisos, items = [], {}

    def anadir(c, raciones):
        for j, (_, f) in enumerate(c["prod"].iterrows()):
            uno = len(c["prod"]) == 1 or raciones <= 2 * f["racs_envase"]
            parte = raciones if uno else (math.ceil(raciones / 2) if j == 0 else raciones // 2)
            if parte <= 0:
                continue
            it = items.setdefault(int(f["product_id"]), {"fila": f, "plan": 0})
            it["plan"] += parte
            if uno:
                break

    cache_cats = {g: elegir(df, g, objetivo) for g in GRUPOS}
    k = {"proteina": 4, "lacteo": 2, "base": 2, "verdura": 2, "fruta": 2, "extra": 1}
    plan = {g: round(por_dia[g] * dias) for g in GRUPOS}

    def ejecutar():
        items.clear()
        for g, total in plan.items():
            for c, r in repartir(cache_cats[g], total, k[g]):
                anadir(c, r)
        aceite = df[df["categoria_id"] == 112]
        # la categoría mezcla aceites, vinagres y sal: solo se propone aceite
        nombres = aceite["nombre"].map(sin_tildes).str.lower()
        solo_aceite = aceite[nombres.str.contains("aceite", regex=False)
                             & ~nombres.str.contains("vinagre|spray", regex=True)]
        aceite = solo_aceite
        if not aceite.empty and dias >= 3:
            a = aceite.assign(score=puntuar(aceite, objetivo)).sort_values("score", ascending=False).iloc[0]
            items.setdefault(int(a["product_id"]), {"fila": a, "plan": 0})["plan"] += 2 * dias
        for it in items.values():
            it["envases"] = max(1, math.ceil(it["plan"] / it["fila"]["racs_envase"]))

    def total_de(col):
        return sum(float(np.nan_to_num(i["fila"][col])) * i["plan"] for i in items.values())

    ejecutar()
    paso = max(1, dias // 2)

    def bajar():
        for g, minimo in (("base", 1), ("extra", 0), ("lacteo", 1), ("fruta", 1)):
            while total_de("kcal_racion") / dias > meta_kcal * 1.04 and plan[g] > minimo * dias:
                plan[g] = max(minimo * dias, plan[g] - 1)
                ejecutar()

    if meta_kcal:  # ajustar calorías a la meta
        bajar()
        def subir():
            for g, tope in (("base", 4), ("lacteo", 3), ("fruta", 3), ("extra", 2), ("verdura", 3),
                            ("base", 6), ("extra", 4), ("lacteo", 4), ("proteina", 4), ("fruta", 5)):
                while total_de("kcal_racion") / dias < meta_kcal * 0.97 and plan[g] < tope * dias and cache_cats[g]:
                    plan[g] += paso
                    ejecutar()
        subir()
        if total_de("kcal_racion") / dias < meta_kcal * 0.93:
            # los productos más ligeros no llegan: se prueban otros más energéticos
            for g in ("base", "lacteo", "extra", "fruta"):
                cache_cats[g] = elegir(df, g, "mantener")
            ejecutar()
            subir()
            bajar()
    # si falta proteína se suben primero las raciones de proteína y luego las de lácteos
    for g, tope in (("proteina", 4.0), ("lacteo", 3.0), ("proteina", 6.0), ("lacteo", 4.0)):
        while total_de("prot_racion") < meta_prot * dias * 0.98 and plan[g] < tope * dias and cache_cats[g]:
            plan[g] += paso
            ejecutar()
    if meta_kcal:  # la proteína añadida puede haber subido las calorías
        bajar()

    nombres = {"proteina": "proteínas", "lacteo": "lácteos", "base": "cereales y pan",
               "verdura": "verdura", "fruta": "fruta"}
    for g, n in nombres.items():
        if not cache_cats[g]:
            avisos.append("No hay productos compatibles en la categoría «%s» con tus respuestas." % n)

    return df, items, meta_prot, meta_kcal, avisos, total_de("prot_racion"), total_de("kcal_racion")


def fmt_producto(it, dias):
    f, env = it["fila"], it["envases"]
    racs = int(it["plan"])
    modelo = f["fuente_nutricional"] == "estimacion_modelo"
    # se avisa de que la proteína es estimada solo cuando es relevante (no en fruta o patata, que casi no aportan)
    estimada = modelo or (f["fuente_nutricional"] == "valor_referencia" and float(f["prot_racion"] or 0) >= 4)
    consejo = ""
    if str(f["congelable"]) == "si" and racs >= 4 and dias >= 4:
        consejo = f["consejo"] or "Se puede congelar"
    elif str(f["congelable"]) == "si" and racs >= 2:
        consejo = "Congelable"
    return {
        "id": int(f["product_id"]), "nombre": f["nombre"], "categoria": f["categoria"],
        "macro": MACRO.get(int(f["categoria_id"]), "Despensa"),
        "envases": int(env), "raciones": racs, "racion_texto": f["racion_texto"] if racs else "1 envase",
        "precio": round(float(f["precio_unidad"]) * env, 2),
        "precio_envase": round(float(f["precio_unidad"]), 2),
        "peso_kg": round(float(f["peso_kg"]), 2),
        "consejo": consejo, "proteina_estimada": bool(estimada),
        "prot_100g": None if pd.isna(f["proteina_100g"]) else round(float(f["proteina_100g"]), 1),
        "kcal_100g": None if pd.isna(f["kcal_100g"]) else round(float(f["kcal_100g"])),
        "grasa_100g": None if pd.isna(f["grasa_100g"]) else round(float(f["grasa_100g"]), 1),
        "prot_racion": round(float(f["prot_racion"]), 1), "racs_envase": int(f["racs_envase"]),
        "racion_g": int(f["racion_g"]), "consejo_txt": str(f["consejo"] or ""),
        "metodo": "modelo" if modelo else ("referencia" if estimada else "etiqueta"),
        "prot_rango": [round(float(f["proteina_rango_bajo"]), 1), round(float(f["proteina_rango_alto"]), 1)]
        if modelo and not pd.isna(f["proteina_rango_bajo"]) else None,
        "origen": ("estimación de un modelo de Machine Learning" if modelo else
                   "valor de referencia (%s)" % f["tipo_referencia"]) if estimada else "Open Food Facts",
        "alergenos": [a for a in str(f["alergenos"]).split("|") if a],
    }


# ---------------------------------------------------------------- rutas

@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/logo.png")
def logo():
    return send_from_directory(RAIZ / "docs/entregas/img", "logo_compra_a_tu_medida.png")


@app.route("/api/compra", methods=["POST"])
def api_compra():
    datos = request.get_json(force=True)
    dias = int(datos["dias"])
    df, items, meta_prot, meta_kcal, avisos, prot_total, kcal_total = construir(datos)
    productos = [fmt_producto(i, dias) for i in items.values()]
    total = round(sum(p["precio"] for p in productos), 2)
    cobertura = prot_total / (meta_prot * dias) if meta_prot else 0
    hay_estimados = any(p["proteina_estimada"] for p in productos)
    if not productos:
        avisos.append("Con tus respuestas no hemos encontrado productos compatibles. Prueba a quitar alguna exclusión.")
    elif cobertura < 0.95:
        avisos.append("Con tus exclusiones llegamos al %d %% de tu proteína. Te faltan unos %d g en total." % (
            round(cobertura * 100), round(meta_prot * dias - prot_total)))
    if meta_kcal and productos and kcal_total / dias > meta_kcal * 1.15:
        avisos.append("Con tus filtros no hemos podido bajar de unas %d kcal al día." % (round(kcal_total / dias / 10) * 10))
    grupos = {}
    for p in sorted(productos, key=lambda x: (ORDEN_MACRO.index(x["macro"]), -x["precio"])):
        grupos.setdefault(p["macro"], []).append(p)
    return jsonify({
        "grupos": [{"nombre": n, "productos": grupos[n]} for n in ORDEN_MACRO if n in grupos],
        "total": total, "raciones": sum(p["raciones"] for p in productos), "kcal_meta": round(meta_kcal),
        "productos": len(productos),
        "prot_total": round(prot_total), "prot_meta": round(meta_prot * dias),
        "cobertura": round(cobertura * 100), "hay_estimados": hay_estimados,
        "kcal_dia": round(kcal_total / dias), "avisos": avisos,
    })


if __name__ == "__main__":
    app.run(port=5050)
