# Optimización de horarios escolares mediante búsqueda local

Demo de horarios para dos colegios ficticios, uno de 18 sesiones y uno saturado
de 36. Asigna talleres a bloques y salas según disponibilidad, incompatibilidades
y preferencias. Compara el constructivo original, primera mejora, recocido
simulado y una búsqueda híbrida. Puedes bloquear una sala y ver qué sesiones
se mueven.

[Probar la demo](https://patriciofigueroa.github.io/optimizador-horarios/) · [Benchmark de búsqueda](benchmarks/search_results.md) · [Datos por instancia](benchmarks/search_results.csv)

## Ejecutar

Requiere Python 3.12 y Node.js 24 para el entorno de desarrollo.

### Demo web

```sh
npm ci
npm run dev
```

Abre [http://127.0.0.1:4173](http://127.0.0.1:4173) y pulsa **Bloquear y recalcular**
con el laboratorio del martes a las 09:20. Compara los métodos y usa **Quitar
bloqueo** para volver al horario original. El mismo motor de Python se ejecuta
dentro de un Web Worker mediante Pyodide. El navegador realiza el cálculo sin una
API ni una cuenta. [Avisos de Pyodide y CPython](web/licenses/README.txt).

Para probar datos propios, copia el [escenario de ejemplo](web/demo.json) y
cárgalo con **Importar escenario JSON**. El archivo contiene `days`, `periods`,
`rooms` y `sessions`. Cada sesión requiere `id`, `title`, `teacher`, `group` y
`rooms`. Si omites `allowed`, se permiten todos los bloques. `preferred` indica
los bloques preferidos dentro de esa disponibilidad. En `conflicts` puedes
incluir pares de identificadores de sesión. En `blocked`, pares de índice de
bloque y sala. Los índices parten en cero y avanzan por día.

**Descargar solución JSON** guarda el escenario usado, el método, el costo,
la factibilidad y la asignación de cada sesión. Las sesiones pendientes quedan
identificadas en el mismo archivo. Puedes volver a cargar ese archivo para
reutilizar su escenario y sus bloqueos.

### Caso por consola

No requiere `ortools`: solo usa el motor de `web/engine.py`.

```sh
python -m scripts.case
python -m scripts.case --block 7 Laboratorio
```

Cada bloque se identifica desde cero y los índices avanzan por día. El bloque 7
corresponde al segundo bloque del martes en el escenario de ejemplo.

### Replanificar con el mínimo de cambios

Si una sala deja de estar disponible después de publicar un horario, CP-SAT
puede buscar un horario completo que mueva la menor cantidad de sesiones.
Entre las soluciones con igual cantidad de cambios, minimiza las horas muertas
y las preferencias incumplidas.

```sh
python -m pip install -r requirements-benchmark.txt
python -m scripts.case --block 7 Laboratorio --preserve-existing
```

Por defecto parte del horario híbrido anterior al bloqueo. Para usar una
solución descargada desde la demo, agrega `--baseline horario-solucion.json`.
El escenario se lee de ese mismo archivo, con los bloqueos que ya tenía al
descargarlo, así que no indiques otro escenario. Se considera
un cambio si varía el bloque o la sala de una sesión previamente asignada.
Completar una sesión pendiente no es un cambio. `OPTIMAL` certifica el mínimo
dentro de estas reglas. `FEASIBLE` indica que CP-SAT encontró una solución sin
certificarlo. `INFEASIBLE` certifica que no existe un horario completo y
`UNKNOWN` indica que el solver no pudo resolverlo dentro del límite.

Agrega `--allow-partial` para conservar la mayor cantidad de sesiones cuando
falta capacidad. Primero minimiza las sesiones pendientes. Luego minimiza
los cambios al horario anterior y el costo blando, en ese orden. Por ejemplo,
al bloquear el laboratorio en el bloque 6 del colegio saturado, CP-SAT
certifica que deben quedar pendientes al menos 1 de las 36 sesiones y
encuentra un horario que mantiene las otras 35 asignaciones. Ese caso
necesita `--time-limit 60`: con el límite por defecto de 5 segundos puede
quedar en `FEASIBLE`.

```sh
python -m scripts.case web/demo-saturated.json --block 6 Laboratorio --preserve-existing --allow-partial --time-limit 60
```

Para repetir la evaluación de cierres, ejecuta `python -m benchmarks.replan`.
En el colegio de ejemplo, cerrar por separado las 18 combinaciones ocupadas de
bloque y sala produjo horarios completos en ambos métodos. Recalcular con el
híbrido movió en promedio 4,39 sesiones y obtuvo un costo blando medio de 0,44.
CP-SAT certificó que bastaba mover una sesión por caso, con costo medio de 0,61.
En el colegio saturado, los 36 cierres dejaron capacidad insuficiente para un
horario completo. La prueba usa dos escenarios ficticios y un cierre a la vez.

### Pruebas

Usa Python 3.12, como la integración continua.

```sh
python -m pip install -r requirements-benchmark.txt
python -m unittest discover -s tests -v
npm test
```

### Benchmark

```sh
python -m benchmarks.compare_search --seed-start 100 --trials 24 --budget 3000
```

## Modelo de optimización

Cada sesión dura un bloque y se asigna a una sala compatible. Una asignación
factible ubica todas las sesiones sin topes de docente, curso o sala. También
respeta la disponibilidad y las incompatibilidades explícitas entre sesiones.
Un segundo validador comprueba estas reglas antes de etiquetar el horario.

El costo de búsqueda es `M × infracciones + 2 × horas muertas + preferencias incumplidas`.
Una hora muerta es un bloque libre entre la primera y la última sesión del mismo
docente en un día. Una preferencia se incumple cuando una sesión con bloques
preferidos se asigna a otro bloque permitido. `M` supera cualquier costo blando
posible. Resolver una infracción siempre tiene prioridad. El costo que muestra
el calendario es el costo blando, con la factibilidad indicada por separado.

El constructivo asigna sesiones en orden aleatorio y elige la ubicación de menor
costo, con desempates aleatorios. Primera mejora y recocido comparten ese
horario inicial. Los movimientos reubican una sesión o intercambian dos
asignaciones. Primera mejora acepta la primera disminución estricta. El recocido
puede aceptar movimientos neutros y peores según su temperatura y registra el
mejor horario encontrado durante la ejecución.

### Complejidad

La factibilidad de la formulación general admite una reducción desde 3-coloración.
Cada vértice se convierte en una sesión con disponibilidad para los tres bloques.
Se asigna a cada sesión su propia sala, grupo y docente. Cada arista se traduce
en una incompatibilidad explícita. Un color corresponde a un bloque. Una
3-coloración existe si y solo si el horario es factible. Verificar un horario
también toma tiempo polinomial, de modo que esa variante de decisión es
NP-completa y optimizar su costo es NP-hard.

En el caso histórico de intervalos fijos donde el único conflicto es el solapamiento,
el mínimo número de días coincide con el máximo número de intervalos simultáneos.
Puede obtenerse exactamente en tiempo `O(n log n)` mediante partición de
intervalos.

### Búsqueda híbrida

1. Construye varios horarios con tres criterios de ordenación. **Dominio
   mínimo** prioriza la sesión con menos colocaciones disponibles. **Grado**
   prioriza la que comparte restricciones con más sesiones. **Preferencias**
   prioriza dominio mínimo y elige el bloque poniendo las horas muertas y
   preferencias por delante de la cantidad de opciones que deja a otras sesiones,
   una vez igualados los dominios que quedarían vacíos.
2. Propaga incompatibilidades por bloque y sala. Un índice de máscaras de bits
   elimina opciones incompatibles en cada colocación. Si todos los arranques
   dejan sesiones pendientes, ejecuta retroceso acotado con distintos órdenes.
3. Libera grupos de sesiones, dando prioridad a las que impiden colocar o
   mejorar otra sesión, y vuelve a resolver ese subconjunto. Alterna
   reparaciones pequeñas y grandes. Conserva el mejor horario y poda ramas
   cuando ni siquiera su costo mínimo de preferencias permitiría mejorarlo.

La búsqueda devuelve la mejor solución obtenida dentro del presupuesto. El
validador comprueba la factibilidad antes de mostrarla. Un horario parcial
significa que la búsqueda no encontró una solución completa.

## Evaluación

Comparamos **once variantes** en cuatro familias de instancias sintéticas.
La calibración usó semillas 0–11 y la validación reservó semillas 100–123.
Cada búsqueda tuvo un tope de 3.000 intentos, incluyendo construcciones y
reinicios. Una evaluación de vecino y una colocación guiada tienen costos
de cómputo diferentes. El [informe](benchmarks/search_results.md) incluye
también la latencia de cada método.

| Familia | Recocido original | Cartera de constructivos | Retroceso acotado | Híbrido |
| --- | ---: | ---: | ---: | ---: |
| Pequeña (12 sesiones) | 24/24 | 24/24 | 24/24 | 24/24 |
| Mediana (24 sesiones) | 24/24 | 24/24 | 24/24 | 24/24 |
| Saturada (36 sesiones) | 3/24 | 5/24 | 24/24 | 24/24 |
| Mixta (48 sesiones) | 13/24 | 22/24 | 24/24 | 24/24 |

En las saturadas, el retroceso encontró los primeros horarios factibles.
Las reparaciones posteriores redujeron su costo blando medio de **17,71 a
13,12**. El híbrido igualó los cuatro óptimos saturados certificados por
CP-SAT. En la familia mixta, redujo el costo blando en los 13 casos que
también resolvió el recocido original, en **10,62 puntos en promedio**.

El recocido con cuatro reinicios igualó al original en factibilidad saturada
y perdió casos mixtos. Los constructivos de dominio mínimo y grado mejoraron
factibilidad en algunos escenarios, aunque dejaron costos altos. Esos
resultados motivaron combinar arranques, retroceso y reparación.

En calibración se contrastaron varios tamaños de vecindario y una búsqueda
global al final. Alternar tamaños dio el mejor costo medio mixto entre las
variantes probadas y empató el mejor costo saturado de esa prueba. Los
resultados de la versión original siguen en el [benchmark inicial](benchmarks/results.md).

En las primeras doce instancias saturadas reservadas, el híbrido completó
1/12 con 250 intentos, 9/12 con 750 y 12/12 con 1.500. Esto muestra cuánto
influye el presupuesto de búsqueda. Se puede repetir con
`python -m benchmarks.compare_search --seed-start 100 --trials 12 --families saturada --references 0 --budget 750 --output /tmp/horarios-750`.

## Autoría y antecedente

**Coautores del trabajo original** — Patricio Figueroa y [Gabriel Sanzana](https://github.com/GabrielSanzana). La demo, el modelo
escolar y el benchmark de este repositorio son una implementación posterior
basada en ese informe y en su notebook de búsqueda local.

En una repetición con semillas fijas de las funciones originales, ambos métodos
encontraron horarios en los 10.000 casos de cinco tareas, acorde al hecho de
que siempre queda un día vacío al colocar como máximo cinco tareas en siete
días. La celda guardada usa ocho tareas y 100.000 ejecuciones. Al repetir esa
configuración sobre las mismas instancias por semilla, obtuvimos 1.358 fallos del
constructivo y 266 del método que selecciona entre diez construcciones y aplica
primera mejora. La diferencia incluye el efecto de los reinicios.

La comparación guardada con doce tareas usa primera mejora como segundo
método. La etiqueta impresa decía «solución inicial». Con 5.000 instancias
y semillas fijas obtuvimos promedios de 0,1294 para primera mejora y 0,1181
para el recocido del notebook, donde un valor mayor es mejor. El generador
de vecinos de ese recocido solo devolvía mejoras, por lo que la aceptación
probabilística de movimientos peores no tenía efecto. La implementación de este
repositorio sí permite esos movimientos.

## Licencia

El código está bajo licencia [MIT](LICENSE). Pyodide y CPython conservan sus propias licencias, listadas en [web/licenses](web/licenses/README.txt).
