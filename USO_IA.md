# Declaración de uso de IA

| Campo | Detalle |
|---|---|
| Herramienta | Claude (Anthropic), modelo Claude Opus 5.5, mediante Claude Code (aplicación de escritorio). |
| Fecha | 2026-12-07 |
| Consulta | Se solicito ayuda con la programacion para realizar los códigos y los encaminar el proyecto. |
| Contenido incorporado | Bloques de `apdl/modelo_base.mac`; funciones de `src/modelo.py` y `src/referencia.py`; `src/postproceso.py`; columnas `Fapl_N`, `u_rel_mm`, `tiempo_s` en `src/estudio.py`; claves extra en `src/ejecutar_apdl_base.py`; borrador de `informe/main.tex`, README (sección de ejecución), BITACORA. |
| Comprobación independiente | Ejecución real en MAPDL 2026 R1 Student local; comparación con la referencia analítica, equilibrio, equivalencia APDL–PyMAPDL y linealidad (`salidas/verificacion.csv`). El equipo revisó cada bloque generado contra la documentación de PLANE182 y *GET, recalculó a mano ybar, D y la flecha EB, y confirmó que el informe solo usa cifras de `informe/generado/valores.tex`. |
| Decisión | Se aceptaron los bloques del modelo tras verificar equilibrio, equivalencia APDL–PyMAPDL y referencia analítica. Se detectó y corrigió una estimación manual errónea de tensiones y se ajustó la redacción del informe. Las conclusiones sobre la discrepancia con Euler–Bernoulli se aceptaron solo porque la salida `u_rel_mm` las respalda. |

No se incluyeron datos personales ni credenciales en las consultas.
La defensa individual (`defensa/main.tex`) y los cuestionarios se realizan sin asistencia generativa; la IA no redactó esas respuestas.
