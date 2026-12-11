# H03 | Viga bicapa automatizada en APDL y PyMAPDL

Equipo Creutez_Tejos: David Creutez y Lucas Tejos.

En este proyecto modelamos una viga bicapa madera–hormigón en 2D, con ancho común de 200 mm, por comandos APDL, y la automatizamos con PyMAPDL. Comparamos tres mallas, elegimos una con evidencia y ejecutamos un barrido de 9 combinaciones de carga q y módulo del hormigón Ec. El enunciado original está en `CONSIGNA.html` y el formato de resultados en `CONTRATO_RESULTADOS.md`.

## Qué completamos
- `apdl/modelo_base.mac`: elemento, materiales, apoyos, fuerzas nodales consistentes, solución y lectura de resultados por material (caso M1).
- `src/modelo.py`: los mismos tres bloques (propiedades, contorno/carga y extracción) con métodos PyMAPDL. Cada línea indica en un comentario su comando APDL equivalente.
- `src/referencia.py`: referencia de Euler–Bernoulli independiente del solver (eje neutro, rigidez, flecha, reacciones y tensiones).
- `src/postproceso.py`: regenera desde los CSV las verificaciones, tablas, figuras y cifras del informe.
- `tests/test_referencia.py`: pruebas de la referencia analítica. `tests/test_malla.py` venía suministrado y solo prueba la geometría.

La geometría (`apdl/malla_base.mac` y `src/malla_2d.py`), el lanzador de sesiones y la gestión de casos venían suministrados. En `src/estudio.py` agregamos las columnas `Fapl_N`, `u_rel_mm` y `tiempo_s`, y en `src/ejecutar_apdl_base.py` guardamos además la resultante aplicada y el número de elementos y nodos.

## Entorno que usamos
Windows 11, Python 3.12.10, PyMAPDL 0.74.1 y Ansys Mechanical APDL 2026 R1 Student con licencia local. Las versiones completas están en `requirements-lock.txt` y en `salidas/*/versiones.txt`.
PyMAPDL no incluye el solver: para reproducir el estudio se necesita MAPDL instalado y una licencia accesible.
Ansys Student imprime "MAPDL VERIFICATION RUN ONLY" en los logs. Es una marca de la licencia estudiantil, no un error.

## Cómo reproducir el estudio
Abrimos la carpeta del proyecto en VS Code y ejecutamos, en este orden:

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe src\ejecutar_apdl_base.py
.venv\Scripts\python.exe src\estudio.py --fase convergencia
.venv\Scripts\python.exe src\estudio.py --fase parametrico --malla M2
.venv\Scripts\python.exe src\postproceso.py
```
En Linux se usa `.venv/bin/python`. Para compilar el informe en `informe/`: `pdflatex main.tex`, `bibtex main`, `pdflatex main.tex`, `pdflatex main.tex`.

## Qué produce cada paso
- `salidas/apdl_*/`: el caso M1 por comandos APDL (`resultados_apdl.json`, `ejecucion.out`, `comandos.log`).
- `salidas/convergencia_*/resultados.csv`: las mallas M1, M2 y M3 con los datos base, una fila por malla con su estado y log.
- `salidas/parametrico_*/resultados.csv`: las 9 combinaciones q × Ec en la malla elegida.
- `src/postproceso.py` toma la ejecución más reciente de cada tipo (o las que se indiquen con `--apdl`, `--conv` y `--param`) y escribe `salidas/verificacion.csv`, `salidas/tabla_convergencia.csv`, `salidas/referencia_analitica.csv`, `salidas/postproceso_fuentes.json`, las figuras en `informe/figures/` y los archivos de `informe/generado/`.

El informe toma todas sus cifras de `informe/generado/valores.tex`, así que no pegamos valores a mano. Si se vuelve a correr el estudio, basta con ejecutar el postproceso y recompilar.

Los casos que fallan quedan en el registro con estado `fallo` y su mensaje; nunca los transformamos en ceros.

## Decisiones principales
- Elegimos la malla M2 para el barrido porque, al pasar a M3, la flecha cambia 0,39 % (criterio ≤ 2 %) y las tensiones 0,03 % (criterio ≤ 5 %). La justificación está en la sección 4 del informe y en las filas `M2->M3` de `salidas/verificacion.csv`.
- Agregamos la salida `u_rel_mm`, la flecha relativa medida sobre la interfaz, para separar el efecto del apoyo puntual del error de malla y del corte.
- Usamos los criterios del estudio (equilibrio ≤ 0,1 %, flecha ≤ 2 %, tensiones ≤ 5 %) como umbrales del ejercicio, no como criterios normativos de seguridad. Pasar estas pruebas verifica el modelo, pero no es una validación experimental.

## Entrega
No subimos `.venv`, `.git`, credenciales ni los binarios del solver (`*.rst`, `*.db`, `*.esav`, `*.full`), que se regeneran con los comandos anteriores. Los logs de texto sí se incluyen.
Generamos el ZIP desde el commit entregado, con el PDF ya incluido en `informe/`:

```
git archive --format=zip -o ..\E03_U3_Creutez_Tejos.zip HEAD
```
Antes de subirlo, extraemos el ZIP en otra carpeta y comprobamos la estructura con `python verificar_entrega.py .`.
