# TFM: Lista de la compra ajustada a un objetivo nutricional (Mercadona)

**Aplicación publicada:** https://compra-a-tu-medida.onrender.com (la primera carga puede tardar hasta un minuto, porque el plan gratuito duerme la app cuando no se usa).

Herramienta para hacer la compra en Mercadona según un objetivo nutricional (por ejemplo, una dieta alta en proteína o un déficit calórico). La aplicación se llama "Compra a tu medida": le dices tu objetivo, cuántos días compras y qué no puedes o no quieres comer, y te propone qué comprar, cuántas raciones da cada producto, cuánto cuesta y qué se puede congelar.

Este repositorio contiene la preparación de datos (entrega 2), el experimento de Machine Learning para estimar la proteína de los productos sin datos nutricionales (entrega 3), el diseño del frontal con sus mockups (entrega 4) y la aplicación funcional del MVP.

## Cómo arrancar la aplicación

1. Instala las librerías: `pip install -r requirements.txt`
2. Arranca el servidor desde la carpeta del repositorio: `python app/servidor.py`
3. Abre en el navegador http://127.0.0.1:5050

La aplicación usa el puerto 5050 porque en Mac el 5000 suele estar ocupado por AirPlay. Para pararla, pulsa `Ctrl + C` en la terminal.

No hace falta ejecutar ningún notebook: la aplicación lee `data/app/productos_mvp.csv` (la tabla final de productos) y `data/manual/raciones_categoria.csv` (la ración de cada categoría y si se puede congelar).

Cómo decide qué comprar: no usa IA generativa. Es un algoritmo con reglas. Primero filtra los productos según tu dieta, tus alergias y lo que no te gusta. Después puntúa los productos de cada categoría según tu objetivo (por ejemplo, más proteína por euro para "alta en proteína", menos calorías por ración para "déficit"). Por último reparte las raciones por grupos de alimentos y ajusta la cantidad hasta acercarse a tu meta de proteína o de calorías al día.

Los perfiles que guardas en la aplicación se quedan en tu navegador, no en el servidor.

## Qué hay en el repositorio

- `app/servidor.py` y `app/templates/index.html`: la aplicación (servidor en Flask y página web con el asistente de 5 pasos, la compra por categorías, la ficha de producto y la lista para el súper).
- `data/app/productos_mvp.csv`: la tabla de productos que usa la aplicación (ver el apartado de fuentes de datos, porque contiene datos reales de Mercadona).
- `pipeline_bronze_silver_gold.ipynb`: el proceso completo de la entrega 2, con explicaciones, de los datos en bruto a la tabla final (3 categorías: arroz, legumbres y pasta).
- `pipeline_ampliado.ipynb`: el mismo proceso ejecutado sobre 43 subcategorías de alimentos envasados, para tener datos suficientes para entrenar y validar un modelo (entrega 3). Incluye el registro de la fecha real de cada descarga, el tratamiento de los productos en litros y los instantáneos (fuera del ranking por euro) y la preparación de un test nuevo con productos que el modelo no ha visto.
- `pipeline_mvp.ipynb`: el proceso del MVP, con 64 categorías (incluye carne, pescado, fruta, verdura y lácteos). Añade valores de referencia para los productos frescos, los alérgenos y la compatibilidad con dietas (vegana, vegetariana, pescetariana) a partir de los ingredientes de Open Food Facts.
- `experimento_ml.ipynb`: el experimento de Machine Learning de la entrega 3: baseline, modelos, validación, rango de error, test nuevo, comprobación con etiquetas reales de productos sin datos y regla final por categoría y estado.
- `docs/entregas/`: documentos de cada entrega (`01_ideas_producto.md`, `02_datos_y_preparacion.md`, `03_machine_learning.md`, `04_diseno_frontal_ux.md`). Las imágenes de los mockups y el logo están en `docs/entregas/img/`.
- `resultados/`: métricas de los modelos, validación cruzada, test nuevo y fiabilidad por categoría y por categoría y estado (solo cifras agregadas, sin datos de productos).
- `data/sample/`: una muestra inventada (no son datos reales de Mercadona) para enseñar cómo se cruzan los precios y la nutrición por código de barras.
- `data/manual/correcciones_manuales.csv`: las correcciones manuales que hice tras comprobar etiquetas, con el motivo y la fuente de cada una.
- `data/manual/muestra_etiquetas.csv` y `data/manual/muestra_etiquetas_2.csv`: las dos muestras de productos sin datos nutricionales cuya etiqueta miré a mano (26 y 27 productos) para comprobar el error de las estimaciones. Solo guardan el identificador, el nombre, el grupo y el enlace del producto.
- `data/manual/valores_referencia_frescos.csv`: valores nutricionales medios por tipo de alimento (111 tipos) para los productos frescos que no tienen datos propios. Los he contrastado en parte con BEDCA y con etiquetas de Mercadona.
- `data/manual/raciones_categoria.csv`: el tamaño de ración de cada categoría, si se puede congelar y el consejo que muestra la aplicación.
- `data/raw/registro_descargas.csv`: se crea al ejecutar el pipeline y anota la fecha real en que llegó cada archivo descargado. Como `data/raw` no se sube al repositorio, este archivo tampoco.
- `requirements.txt`: librerías necesarias.

## Cómo ejecutar los notebooks

Solo hace falta si quieres regenerar los datos desde cero.

1. Instala las librerías: `pip install -r requirements.txt`
2. Abre `pipeline_bronze_silver_gold.ipynb` (entrega 2), `pipeline_ampliado.ipynb` (entrega 3) o `pipeline_mvp.ipynb` (MVP) con Jupyter o VS Code.
3. Cambia el texto del `User-Agent` en la primera celda de código (la línea `headers = ...`) por tu nombre o email (Open Food Facts lo pide).
4. Ejecuta todas las celdas de arriba abajo. El de la entrega 2 tarda unos minutos y el ampliado y el del MVP bastante más (entre 30 y 60 minutos la primera vez o más), porque hacen pausas entre peticiones. Si se corta, al volver a ejecutarlo retoma lo que ya está descargado.
5. Para el experimento de la entrega 3, ejecuta después `experimento_ml.ipynb`. Necesita `data/gold/productos_gold_ampliado.csv`, `data/gold/test_nuevo.csv` y `data/silver/productos_silver_ampliado.csv`, que genera el pipeline ampliado, así que hay que ejecutar primero ese notebook entero.
6. Para actualizar los datos de la aplicación, ejecuta `pipeline_mvp.ipynb` entero y copia `data/gold/productos_mvp.csv` a `data/app/productos_mvp.csv`.

Los notebooks crean las carpetas `data/raw`, `data/silver` y `data/gold`. Esas carpetas no se suben al repositorio (ver licencias), así que se generan al ejecutarlos. El catálogo de Mercadona cambia con el tiempo, por lo que el número de productos puede variar un poco. Las etiquetas que miré a mano están escritas en `experimento_ml.ipynb` con la fecha en que las miré (22/11/2026), así que esa comprobación se puede repetir con otro catálogo, pero las muestras de productos pueden no coincidir.

## Fuentes de datos y licencias

**Mercadona.** Catálogo, precios, tamaños y códigos de barras, obtenidos de la API interna de su tienda online (https://tienda.mercadona.es). No es una API oficial y no tengo autorización de Mercadona. Sus términos limitan el uso de la información a fines personales y no permiten copiarla ni reproducirla sin consentimiento por escrito. Uso los datos solo con fines académicos. No subo los datos descargados en bruto ni el Gold de las entregas 2 y 3, y la muestra de `data/sample/` es inventada.

Sí hay datos reales de Mercadona en el repositorio, y prefiero decirlo claramente: las filas que se ven en las salidas de los notebooks, las correcciones manuales (`data/manual/correcciones_manuales.csv`), las dos muestras de etiquetas (`data/manual/muestra_etiquetas*.csv`, con nombre, grupo y enlace de 53 productos), la proteína de las etiquetas que miré a mano, que está escrita en `experimento_ml.ipynb`, y, desde el MVP, `data/app/productos_mvp.csv`, con unos 1.700 productos (nombre, categoría, precio, tamaño y datos nutricionales). Lo he subido porque la aplicación no funciona sin él y quiero que se pueda arrancar directamente desde el repositorio. Lo retiraría si me lo pidieran.

**Open Food Facts.** Los datos nutricionales, los ingredientes y los alérgenos contienen información de Open Food Facts (https://world.openfoodfacts.org), disponible bajo la licencia Open Database License (ODbL, https://opendatacommons.org/licenses/odbl/1-0/). Se cruzan con Mercadona por código de barras.

**Valores de referencia.** Para los productos frescos sin datos propios uso valores medios por tipo de alimento, contrastados en parte con BEDCA y con etiquetas de Mercadona. En la aplicación se marcan como "proteína estimada".

**Alergias.** La aplicación filtra según la información disponible de cada producto. Los productos sin información de ingredientes no se ofrecen a quien declara alguna alergia. Aun así, si tienes una alergia o intolerancia, comprueba siempre la etiqueta del envase antes de comprar.

**Datos personales.** Ninguna de las dos fuentes contiene datos personales. Los perfiles que se guardan en la aplicación se almacenan solo en el navegador de quien la usa.

Más detalle en `docs/entregas/02_datos_y_preparacion.md`, `docs/entregas/03_machine_learning.md` y `docs/entregas/04_diseno_frontal_ux.md`.
