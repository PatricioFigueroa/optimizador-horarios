# Resultados del benchmark

12 semillas por familia y 3,000 evaluaciones como máximo por búsqueda.
Las instancias se generan con un horario factible conocido. Ambas búsquedas comparten
el horario inicial. Los tiempos incluyen la construcción y dependen de la máquina.
El costo blando se promedia solo entre horarios factibles. Para comparar calidad en
las mismas instancias, la última columna usa únicamente los casos donde los tres métodos
encontraron un horario factible. Una brecha de 0 indica que se igualó el óptimo de CP-SAT.

| Instancia | Método | Factibles | Costo blando medio | Primer factible (ms) | Brecha media | Costo en casos comunes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| pequeña | Constructivo | 12/12 | 2.00 | 1.00 | 1.83 | 2.00 |
| pequeña | Primera mejora | 12/12 | 1.25 | 1.00 | 1.08 | 1.25 |
| pequeña | Recocido simulado | 12/12 | 0.67 | 1.00 | 0.50 | 0.67 |
| mediana | Constructivo | 6/12 | 12.00 | 3.01 | — | 12.00 |
| mediana | Primera mejora | 8/12 | 8.88 | 6.08 | — | 9.00 |
| mediana | Recocido simulado | 12/12 | 7.83 | 8.45 | — | 7.50 |
| saturada | Constructivo | 0/12 | — | — | — | — |
| saturada | Primera mejora | 0/12 | — | — | — | — |
| saturada | Recocido simulado | 2/12 | 10.00 | 77.44 | — | — |
| demo | Constructivo | 1/1 | 5.00 | 2.32 | 5.00 | 5.00 |
| demo | Primera mejora | 1/1 | 4.00 | 2.32 | 4.00 | 4.00 |
| demo | Recocido simulado | 1/1 | 1.00 | 2.32 | 1.00 | 1.00 |
| demo con bloqueo | Constructivo | 1/1 | 5.00 | 2.26 | 4.00 | 5.00 |
| demo con bloqueo | Primera mejora | 1/1 | 4.00 | 2.26 | 3.00 | 4.00 |
| demo con bloqueo | Recocido simulado | 1/1 | 2.00 | 2.26 | 1.00 | 2.00 |

En la instancia mediana (semilla 0), el recocido encontró un horario factible y primera mejora se detuvo con 1 infracción pendiente.
