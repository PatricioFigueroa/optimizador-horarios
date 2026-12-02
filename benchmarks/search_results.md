# Comparación de estrategias para horarios escolares

Semillas 100–123. Hasta 3,000 intentos por ejecución.

Las instancias medianas y saturadas usan el generador original. La familia mixta
tiene 48 sesiones, salas alternativas e indisponibilidades. Cada caso fue generado
a partir de un horario factible, que los algoritmos no reciben.

El presupuesto cuenta evaluaciones del objetivo de los métodos originales y
asignaciones tentativas de los guiados. Incluye la construcción y los reinicios.
Estas operaciones tienen costos diferentes. Los tiempos incluyen preparación
y búsqueda y se muestran en milisegundos de la máquina de prueba.

CP-SAT comprueba una muestra de casos con 2 s por instancia. La brecha se calcula
solamente cuando certifica el óptimo y el método obtiene un horario factible.

| Familia | Método | Factibles | Infracciones medias | Costo factible medio | Tiempo mediano (ms) | Mediana primer factible (ms) | Brecha media al óptimo |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| pequeña | constructivo original | 24/24 | 0.00 | 2.04 | 1.01 | 0.97 | 1.25 (n=4) |
| pequeña | primera mejora | 24/24 | 0.00 | 1.75 | 2.26 | 0.93 | 1.25 (n=4) |
| pequeña | recocido original | 24/24 | 0.00 | 0.58 | 52.72 | 0.93 | 0.25 (n=4) |
| pequeña | recocido con reinicios | 24/24 | 0.00 | 0.42 | 50.93 | 0.95 | 0.25 (n=4) |
| pequeña | dominio mínimo | 24/24 | 0.00 | 5.42 | 0.34 | 0.34 | 4.25 (n=4) |
| pequeña | grado | 24/24 | 0.00 | 5.71 | 0.27 | 0.27 | 4.50 (n=4) |
| pequeña | preferencias | 24/24 | 0.00 | 0.96 | 0.25 | 0.25 | 0.75 (n=4) |
| pequeña | cartera | 24/24 | 0.00 | 0.92 | 0.86 | 0.28 | 0.75 (n=4) |
| pequeña | retroceso | 24/24 | 0.00 | 0.92 | 0.84 | 0.26 | 0.75 (n=4) |
| pequeña | reparación | 24/24 | 0.00 | 0.29 | 1.21 | 0.26 | 0.00 (n=4) |
| pequeña | híbrido | 24/24 | 0.00 | 0.29 | 1.26 | 0.29 | 0.00 (n=4) |
| mediana | constructivo original | 10/24 | 0.79 | 8.70 | 3.07 | 3.01 | — |
| mediana | primera mejora | 10/24 | 0.67 | 6.20 | 10.87 | 2.99 | — |
| mediana | recocido original | 24/24 | 0.00 | 7.92 | 89.07 | 5.33 | 5.75 (n=4) |
| mediana | recocido con reinicios | 24/24 | 0.00 | 7.46 | 83.68 | 6.08 | 5.75 (n=4) |
| mediana | dominio mínimo | 24/24 | 0.00 | 18.92 | 0.82 | 0.82 | 15.00 (n=4) |
| mediana | grado | 24/24 | 0.00 | 17.96 | 0.64 | 0.64 | 17.25 (n=4) |
| mediana | preferencias | 24/24 | 0.00 | 7.58 | 0.60 | 0.60 | 4.25 (n=4) |
| mediana | cartera | 24/24 | 0.00 | 6.12 | 2.03 | 0.64 | 4.50 (n=4) |
| mediana | retroceso | 24/24 | 0.00 | 6.12 | 2.00 | 0.64 | 4.50 (n=4) |
| mediana | reparación | 24/24 | 0.00 | 3.50 | 31.03 | 0.64 | 0.50 (n=4) |
| mediana | híbrido | 24/24 | 0.00 | 3.50 | 31.06 | 0.86 | 0.50 (n=4) |
| saturada | constructivo original | 0/24 | 7.04 | — | 3.45 | — | — |
| saturada | primera mejora | 0/24 | 6.08 | — | 18.53 | — | — |
| saturada | recocido original | 3/24 | 1.54 | 15.33 | 120.34 | 77.15 | — |
| saturada | recocido con reinicios | 3/24 | 2.08 | 11.00 | 110.58 | 24.54 | 3.00 (n=1) |
| saturada | dominio mínimo | 2/24 | 1.75 | 19.00 | 0.82 | 0.82 | 9.00 (n=1) |
| saturada | grado | 0/24 | 2.67 | — | 0.64 | — | — |
| saturada | preferencias | 1/24 | 2.67 | 16.00 | 0.60 | 0.63 | — |
| saturada | cartera | 5/24 | 1.17 | 18.60 | 1.99 | 0.90 | 9.00 (n=1) |
| saturada | retroceso | 24/24 | 0.00 | 17.71 | 2.63 | 2.62 | 7.75 (n=4) |
| saturada | reparación | 15/24 | 0.71 | 13.07 | 32.11 | 2.94 | 1.67 (n=3) |
| saturada | híbrido | 24/24 | 0.00 | 13.12 | 32.99 | 2.89 | 0.00 (n=4) |
| mixta | constructivo original | 0/24 | 6.79 | — | 8.05 | — | — |
| mixta | primera mejora | 0/24 | 5.38 | — | 42.81 | — | — |
| mixta | recocido original | 13/24 | 0.54 | 41.92 | 163.38 | 92.28 | 12.00 (n=1) |
| mixta | recocido con reinicios | 1/24 | 2.21 | 36.00 | 140.01 | 136.25 | — |
| mixta | dominio mínimo | 21/24 | 0.17 | 48.90 | 1.28 | 1.29 | 30.50 (n=2) |
| mixta | grado | 1/24 | 2.38 | 47.00 | 1.13 | 1.08 | — |
| mixta | preferencias | 13/24 | 0.62 | 43.77 | 1.04 | 1.05 | — |
| mixta | cartera | 22/24 | 0.08 | 40.05 | 3.52 | 1.08 | 24.50 (n=2) |
| mixta | retroceso | 24/24 | 0.00 | 40.92 | 3.52 | 1.09 | 24.50 (n=2) |
| mixta | reparación | 23/24 | 0.04 | 31.43 | 82.12 | 1.09 | 6.50 (n=2) |
| mixta | híbrido | 24/24 | 0.00 | 31.92 | 80.73 | 1.34 | 6.50 (n=2) |

## Comparaciones sobre las mismas instancias

La diferencia de costo es el costo del híbrido menos el de la referencia.
Cada media usa solo instancias que ambos métodos resolvieron.

| Familia | Referencia | Casos comunes | Diferencia media de costo | Mejor / igual / peor |
| --- | --- | ---: | ---: | ---: |
| pequeña | primera mejora | 24 | -1.46 | 19 / 5 / 0 |
| pequeña | recocido original | 24 | -0.29 | 7 / 17 / 0 |
| pequeña | recocido con reinicios | 24 | -0.12 | 3 / 21 / 0 |
| pequeña | retroceso | 24 | -0.62 | 12 / 12 / 0 |
| mediana | primera mejora | 10 | -3.30 | 9 / 1 / 0 |
| mediana | recocido original | 24 | -4.42 | 24 / 0 / 0 |
| mediana | recocido con reinicios | 24 | -3.96 | 24 / 0 / 0 |
| mediana | retroceso | 24 | -2.62 | 23 / 1 / 0 |
| saturada | recocido original | 3 | -0.67 | 1 / 1 / 1 |
| saturada | recocido con reinicios | 3 | -1.67 | 2 / 0 / 1 |
| saturada | retroceso | 24 | -4.58 | 17 / 7 / 0 |
| mixta | recocido original | 13 | -10.62 | 13 / 0 / 0 |
| mixta | recocido con reinicios | 1 | -8.00 | 1 / 0 / 0 |
| mixta | retroceso | 24 | -9.00 | 24 / 0 / 0 |
