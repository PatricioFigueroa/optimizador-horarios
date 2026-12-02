# Optimización de horarios escolares mediante búsqueda local

Demo de un colegio ficticio. Asigna 18 sesiones a bloques y salas considerando
disponibilidad, incompatibilidades y preferencias. Compara la solución
constructiva, primera mejora y recocido simulado, y permite bloquear una sala
para revisar qué sesiones se mueven.

[Probar la demo](https://patriciofigueroa.github.io/optimizador-horarios/) · [Resultados completos](benchmarks/results.md) · [Resultados por instancia](benchmarks/results.csv)

## Ejecutar

Requiere Python 3.12 y Node.js 24 para el entorno de desarrollo.

```sh
npm ci
npm run dev
```

Abre [http://127.0.0.1:4173](http://127.0.0.1:4173) y pulsa **Bloquear y recalcular**
con el laboratorio del martes a las 09:20. Recorre los tres métodos y usa **Quitar
bloqueo** para volver al horario original. El mismo motor de Python se ejecuta
dentro de un Web Worker mediante Pyodide. El navegador realiza el cálculo sin una
API ni una cuenta. [Avisos de Pyodide y CPython](web/licenses/README.txt).

```sh
python -m scripts.case
python -m scripts.case --block 7 Laboratorio
python -m pip install -r requirements-benchmark.txt
python -m unittest discover -s tests -v
npm test
python -m benchmarks.run --trials 12 --budget 3000
```

Cada bloque se identifica desde cero y los índices avanzan por día. El bloque 7
corresponde al segundo bloque del martes en el escenario de ejemplo.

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

## Evaluación

Usamos 12 semillas por familia y hasta 3.000 vecinos evaluados por búsqueda.
Las instancias sintéticas tienen un horario factible conocido. CP-SAT verifica
el óptimo en instancias pequeñas y en los dos escenarios de la demo.

| Instancia | Constructivo | Primera mejora | Recocido simulado |
| --- | ---: | ---: | ---: |
| Pequeña (12 sesiones) | 12/12 | 12/12 | 12/12 |
| Mediana (24 sesiones) | 6/12 | 8/12 | 12/12 |
| Saturada (36 sesiones) | 0/12 | 0/12 | 2/12 |

En la demo sin bloqueo, el costo blando bajó de **5 a 4** con primera mejora y
de **5 a 1** con recocido. El óptimo certificado fue **0**. En la instancia
mediana con semilla 0, primera mejora terminó con una infracción y recocido
encontró un horario factible. Las instancias saturadas muestran cuánto depende
la tasa de éxito del presupuesto y del nivel de congestión.

## Autoría y antecedente

**Trabajo original de Patricio Figueroa y Gabriel Sanzana.** La demo, el modelo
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
