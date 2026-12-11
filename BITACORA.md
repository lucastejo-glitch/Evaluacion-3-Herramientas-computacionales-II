# Bitácora

| Fecha | Predicción / decisión | Cambio | Prueba y evidencia | Commit |
|---|---|---|---|---|
| 2026-12-07 | El cliente PyMAPDL no incluye el solver; se espera que lance MAPDL 2026 R1 Student local. | `.venv`, `pip install -r requirements.txt`. | `pytest -q`: 5 pasan; `src/verificar_instalacion.py` identifica MAPDL 26.1 (`salidas/instalacion_*`). | d80ea94 |
| 2026-12-07 | Predicción EB: ybar=250 mm, D=1.7e13 N mm², flecha 3.83 mm, R=20 kN; MEF algo mayor por corte y apoyo. | Bloques PENDIENTE de `apdl/modelo_base.mac` (elemento, D/F, solución, *GET por material). | M1 APDL: u=-3.931 mm, R=20000 N; `salidas/apdl_*/resultados_apdl.json`. | d80ea94 |
| 2026-12-07 | Error propio detectado: estimación manual de σ 10 veces mayor. Se revisa antes de culpar al modelo. | Ninguno en el modelo; se recalcula M·(y-ybar)·E/D. | σm=1.47 y σc=-4.41 MPa analíticos coinciden con MEF; se implementa `src/referencia.py` para no depender del cálculo manual. | d80ea94 |
| 2026-12-07 | PyMAPDL debe reproducir APDL M1 exactamente (mismas entradas). | `src/modelo.py`: propiedades, contorno/carga (con relectura de fuerzas) y extracción por material. | Diferencia APDL–PyMAPDL = 0 % en las 5 salidas (`verificacion.csv`). | d80ea94 |
| 2026-12-07 | u_c crece lentamente al refinar; hipótesis: aplastamiento local del apoyo puntual (no error de malla en flexión). | Se agrega salida diagnóstica `u_rel_mm` (flecha relativa sobre la interfaz) y `tiempo_s`. | u_rel cambia 0.02 % M2→M3 y queda +0.4 % sobre EB+corte; u_c cambia 0.39 %. | d80ea94 |
| 2026-12-07 | Decisión: malla M2 para el barrido (criterios cumplidos M2→M3). | `estudio.py --fase parametrico --malla M2`. | 9/9 casos ok; linealidad en q con desviación < 1e-5 %. | d80ea94 |
| 2026-12-07 | Las cifras del informe deben salir de los CSV. | `src/postproceso.py` genera verificacion.csv, tablas, figuras y `informe/generado/valores.tex`. | 119 comprobaciones, 0 incumplimientos (`salidas/postproceso_fuentes.json`). | d80ea94 |

## Contribuciones

El código de los bloques PENDIENTE y del postproceso fue generado con asistencia de IA (Claude) a pedido del equipo; ver `USO_IA.md`. El aporte de los integrantes fue definir el encargo, supervisar y revisar el código, ejecutar y verificar los resultados, e interpretar y comunicar.

| Integrante | Supervisión y revisión de código | Verificación e interpretación |
|---|---|---|
| David Creutez | Revisó `apdl/modelo_base.mac` y `propiedades()`/`contorno_y_carga()` en `src/modelo.py` contra el encargo (PLANE182, KEYOPT, apoyos, resultante −qL). | Ejecutó el caso APDL M1 y el barrido; recalculó a mano ybar = 250 mm, D = 1,7·10¹³ N mm² y la flecha EB = 3,83 mm. |
| Lucas Tejos | Revisó `src/referencia.py`, `extraer()` (selección por material) y `src/postproceso.py`. | Comprobó en `verificacion.csv` la resultante −qL, e_R ≤ 0,1 % y la equivalencia APDL–PyMAPDL. |
| Ambos | Pidieron y revisaron cada cambio antes de aceptarlo. | Decisión de malla (M2), interpretación de la discrepancia con EB y revisión final del informe. |

## Revisión cruzada

| Fecha | Revisor | Hallazgo | Prueba antes/después | Resultado |
|---|---|---|---|---|
| 2026-12-07 | Lucas Tejos | Una estimación manual preliminar de σ era 10 veces mayor que la del MEF. | Se recalculó σ = −E·M·(y−ybar)/D con `src/referencia.py`. | Error en el cálculo manual, no en el modelo: σm = 1,47 MPa y σc = −4,41 MPa coinciden con el MEF. |
| 2026-12-07 | David Creutez | La flecha u_c seguía creciendo al refinar (0,45 % y luego 0,39 %). | Se agregó `u_rel_mm` y se volvió a correr la convergencia. | u_rel converge (0,02 %); la diferencia se atribuye al apoyo puntual, no a la malla. |
| 2026-12-11 | Ambos | Reproducibilidad: el informe debe salir de los CSV. | Se borró `informe/generado/` y se ejecutó `python src/postproceso.py`. | Valores, tabla y figuras regenerados idénticos. |
