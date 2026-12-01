# 05 · Producto mínimo viable (MVP)

**Compra a tu medida** · TFM · Aroa Barberán Martín

## 1. Qué es el MVP

Una aplicación web que propone una compra de supermercado (Mercadona) ajustada al objetivo nutricional de la persona. Se responde a un asistente de cuatro pasos y la aplicación devuelve la lista de productos con cantidades, precio y aporte de calorías y proteína al día.

Funciona con datos reales de productos y **sin inteligencia artificial generativa**: la selección la hace un algoritmo de reglas que se puede explicar paso a paso. El único modelo de Machine Learning (Entrega 3) se usa para estimar la proteína de productos que no la traen en su etiqueta.

## 2. Cómo se usa

1. **Objetivo:** perder peso, mantener, ganar músculo, alta proteína, baja en grasa o alimentación sana.
2. **Comidas y días:** número de comidas al día (3, 4 o 5) y días que cubre la compra.
3. **Exclusiones:** dieta (vegana, vegetariana, pescetariana, flexitariana), alergias e intolerancias y alimentos que no gustan.
4. **Revisión** de las respuestas.
5. **Compra:** productos agrupados por tipo, con cantidad, precio, calorías y proteína al día, y un resumen frente a la meta.

Además:
- **Ya tengo en casa:** se marca un producto, o hasta cierta cantidad, y la lista y el precio se recalculan.
- **Perfiles:** se guardan en el navegador para repetir una compra sin volver a responder.
- **Ficha de producto:** muestra de dónde sale cada dato nutricional y, en los productos estimados, el rango del modelo.
- **Imprimir** la lista y uso en **móvil**.

## 3. Capturas

**Pantalla de bienvenida**

![Bienvenida](img/mvp_1_bienvenida.png)

**Paso 2: la meta cambia según el objetivo** (aquí, alta proteína)

![Meta](img/mvp_2_meta.png)

**Paso 4: exclusiones**, con el aviso sobre la información disponible

![Exclusiones](img/mvp_3_exclusiones.png)

**Tu compra** (alta proteína, vegetariano, sin lactosa). Los productos con la proteína calculada llevan la etiqueta "Proteína estimada".

![Compra](img/mvp_4_compra_proteina.png)

![Final de la compra](img/mvp_5_compra_final.png)

## 4. Datos

El archivo `data/app/productos_mvp.csv` tiene **1.843 productos**:

| Fuente | Productos | Qué aporta |
|---|---|---|
| Open Food Facts | 1.422 | Datos nutricionales de la etiqueta e ingredientes |
| Valores de referencia | 306 | Alimentos frescos sin etiqueta (fruta, verdura, carne, pescado…) con valores medios publicados |
| Estimación del modelo (ML) | 115 | Proteína estimada por el modelo de la Entrega 3, con rango bajo y alto |

Cada producto indica su origen (`fuente_nutricional`) y la aplicación lo muestra en la ficha.

### Productos estimados por el modelo
- Solo se estima la proteína. No se estiman calorías ni grasas.
- Solo se ofrecen en los objetivos de **alta proteína** y **ganar músculo**. En el resto no aparecen.
- No tienen información de ingredientes, así que **nunca se ofrecen a quien declara una alergia**.
- En la ficha aparece naranja y se indica que es "una estimación de un modelo de Machine Learning" con su rango.

## 5. Algoritmo (sin IA generativa)

1. **Filtrar.** Se descartan los productos que no cumplen la dieta, los que contienen (o pueden contener trazas de) un alérgeno declarado, los que coinciden con un alimento que no gusta y los que no tienen datos suficientes. Si la persona declara alergias, solo se ofrecen productos con información de ingredientes.
2. **Puntuar.** Cada producto recibe una puntuación según el objetivo, combinando rangos percentiles de proteína, calorías, grasa, azúcar, precio y proteína por euro, con pesos distintos para cada objetivo.
3. **Elegir.** Se elige el mejor producto de cada categoría dentro de seis grupos: proteínas, lácteos, base (pasta, arroz, pan…), verdura, fruta y extras.
4. **Repartir raciones.** Cada grupo recibe raciones según el número de comidas y días.
5. **Ajustar a la meta.** Se suben o bajan raciones de forma iterativa hasta acercarse a las calorías objetivo (y, en los objetivos de proteína, a la proteína). Si los productos ligeros no llegan, se prueba con otros más energéticos. Se añade aceite de oliva para cocinar.
6. **Resumen.** Se calcula el total, el precio y los avisos que correspondan.

## 6. Pruebas

El script `tests/pruebas_app.py` lanza **64 combinaciones** de respuestas y comprueba cinco reglas. El detalle se guarda en `resultados/pruebas_app.csv`.

Combinaciones probadas:
- Los seis objetivos con 3, 4 y 5 comidas, y compras de 3, 7 y 14 días.
- Dietas vegana, vegetariana, pescetariana y flexitariana con varios objetivos.
- Cada una de las nueve alergias por separado y varias combinaciones (por ejemplo, vegano + gluten + soja, o lactosa + huevo + pescado).
- Una alergia escrita a mano y alimentos que no gustan.

| Regla | Resultado |
|---|---|
| Ningún alérgeno excluido (ni trazas), y todos los productos con información de ingredientes | 64 de 64 |
| Dieta respetada | 64 de 64 |
| Ningún alimento que no gusta | 64 de 64 |
| Meta: calorías entre el 90 % y el 110 % (objetivos de calorías) o cobertura de proteína de al menos el 95 % (objetivos de proteína) | 64 de 64 |
| Productos estimados por el modelo solo en objetivos de proteína | 64 de 64 |
| **Todas las reglas a la vez** | **64 de 64** |

Las pruebas detectaron dos fallos que corregí: una compra vegana o vegetariana en déficit que se pasaba de calorías, y compras de alta proteína vegana o vegetariana que se quedaban en el 92–94 % de la meta.

## 7. Limitaciones

- **No es consejo médico ni dietético.** La aplicación avisa: "Filtramos según la información disponible. Si tienes una alergia grave, revisa siempre la etiqueta del producto". Los datos de alérgenos vienen de Open Food Facts y pueden estar incompletos o desactualizados.
- **Proteína estimada.** En los productos del modelo el valor es una estimación con rango, no una medición. En los valores de referencia no hay rango numérico.
- **Una sola opción por categoría.** El algoritmo elige el mejor producto de cada categoría y a veces repite productos parecidos (por ejemplo, varias verduras congeladas similares). Hoy no se puede cambiar un producto por otro.
- **Precios.** Son los de la base de datos y pueden haber cambiado en el supermercado.
- **Perfiles solo en el navegador.** Se guardan en el propio navegador, sin cuentas ni servidor de usuarios.
- **Solo Mercadona** y solo una persona por compra.
- **Los datos de productos** están en el repositorio porque la aplicación los necesita para funcionar. Son datos de uso académico.

## 8. Siguientes pasos

- Compra para dos personas con perfiles distintos.
- Cambiar un producto por otro equivalente.
- Vista de semana con las comidas.
- Más variedad dentro de cada categoría.
- Publicar la aplicación en un enlace para probarla sin instalar nada.

## 9. Cómo ejecutarlo

**Versión publicada:** https://compra-a-tu-medida.onrender.com. La primera carga puede tardar hasta un minuto, porque el plan gratuito de Render duerme la aplicación cuando no se usa.

**En local:**

Las instrucciones están en el `README.md`. En resumen:

```
pip install -r requirements.txt
python app/servidor.py
```

y abrir http://127.0.0.1:5050 en el navegador.
