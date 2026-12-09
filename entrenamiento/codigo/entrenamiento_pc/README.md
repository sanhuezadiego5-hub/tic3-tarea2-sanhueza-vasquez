# Parte A en el PC

## Enunciado vigente desde el 16 de noviembre de 2026

Ahora se exigen seis modelos: SVM, Naive Bayes, Random Forest, CNN sobre GAF, LSTM y CNN+LSTM. Ver [README_6modelos.md](README_6modelos.md), `config_final_6modelos.json` y `resultados_pc_20261116_6modelos_01`. Los siguientes apartados describen las ejecuciones históricas de ocho modelos.

## Ejecución histórica de ocho modelos con cuatro sujetos

S01/S02 tienen orientación confirmada por el usuario el 12-11-2026 y se incorporan al entrenamiento. Ver [README_4s.md](README_4s.md), `config_final_4s.json` y `resultados_pc_20261112_4s_01`. Las secciones siguientes conservan la documentación de la ejecución inicial con dos sujetos y su estado histórico.

## Documentación histórica: dos sujetos

Estado: entrenamiento completo de los ocho modelos ejecutado por sujeto y al azar por capturas, usando únicamente Diegosan/Vichovas, cuyo montaje está confirmado. Recorte cero por aclaración del usuario; se conservan los giros al correr, sin marcas para excluirlos. S01/S02 son identidades distintas confirmadas y su conversión de m/s² a g está confirmada, pero sus ocho archivos quedan fuera de entrenamiento por orientación/posición sin confirmar. Las pruebas breves permanecen separadas.

Configuración vigente: `config_final_propios.json`. Dataset consolidado definitivo para este ámbito: `resultados_pc_20261111_01/preparado_final_propios`. Resultados: `completo_sujeto`, `completo_azar_captura`; informe conjunto en `entrega/INFORME_FINAL.md` dentro de esa carpeta de resultados.

## Archivos y contrato

- `auditar.py`: inventario recursivo, hashes de archivo y señal, valores finitos, etiquetas, repeticiones, tiempos, secuencias, procedencias, sujetos CSV y cobertura temporal.
- `preparar.py`: segmentación y ventanas estrictas de 400 muestras a 200 Hz. Solo ax, ay, az en g; gravedad conservada; sin filtro, rotación, relleno o interpolación. Paso predeterminado 400 muestras, cero solapamiento. Los recortes se aplican por índices al inicio/final de cada captura; también se pueden configurar por archivo con `capture_overrides`.
- `entrenar.py`: importa directamente las 35 características y los cinco clasificadores de 01, y las arquitecturas CNN GAF 32×32×3, LSTM 64/32 y stacking congelado de 02. No ejecuta 03 ni exportación.
- `verificar_preproceso.py`: verifica límites de ventanas y separación por captura/sujeto.
- `requirements-lock.txt`: versiones realmente instaladas. Entorno: `/home/diego/tic3/Tarea_2/.venv`, Python 3.12.14. El Python 3.14 del sistema no se usa para TensorFlow.

Los scripts 01 y 02 conservan las funciones del proyecto, con FS=200, ventana=400, paso=400 y pureza=1.0. Su antiguo `main` queda deshabilitado porque descarta procedencia y divide ventanas al azar; el punto de entrada real es este flujo. Un CSV inexistente ahora produce error en lugar de generar datos sintéticos. Las copias originales se conservan en `resultados_pc_20261111_01/codigo_original`. La inferencia antigua, el script 03 y los scripts ESP32 no se ejecutaron ni certificaron como compatibles con estos artefactos.

## Decisiones de preparación y exclusiones

Se usa la carpeta encontrada `Muestras_para_entrenamiento`, con `Diegosan`, `Vichovas` y `sensores`. El usuario confirmó que las capturas comienzan con la actividad en curso: **cero segundos de recorte inicial/final**. Los giros durante Correr se conservan porque no hay marcas temporales. Confirmó que S01/S02 son personas distintas de Diegosan/Vichovas y que sus ejes deben dividirse por 9.80665. Falta confirmar la orientación y posición del sensor de los compañeros, por lo que quedan excluidos de entrenamiento. La identidad se configura explícitamente por procedencia y valor de `sujeto`.
`sensores` tiene 19 columnas. La auditoría comprueba numéricamente que ax/ay/az coinciden con `raw * range_g * 9.80665 / 32768`, error máximo 5e-7: evidencia de m/s². El formato propio tiene seis columnas y aceleración en g. La conversión confirmada divide por 9.80665. Se ejecutó en copias de seis columnas con manifiesto, conservando t_s×1000 como timestamp en ms de adquisición legado, sin inventar un reloj nominal; no se usan aún para entrenar. Para sensores existe `t_s`, monotónico, con pasos aproximadamente 4,7–5,4 ms y seq continuo. El timestamp ISO describe recepción agrupada y no se debe usar para declarar huecos físicos. La tasa efectiva de sensores es aproximadamente 202 Hz; el nominal indicado por usuario/sesión es 200 Hz. Se conserva el contrato nominal de 400 muestras sin remuestreo, documentando esa diferencia. `clock=t_s` conserva ese reloj y corta ante intervalos fuera de los límites configurados; `seq_nominal_confirmed` requiere confirmación explícita de semántica antes de reconstruir un reloj nominal. Nunca se usa reconstrucción automática.

Ningún sujeto/clase cumple 180 s. Quieto falta para S01/S02; Correr falta para S02. Dos archivos S02 duran 120 s. Esto se informa como limitación del dataset recibido y no se inventan registros. No se reabre la etapa física.

## Reproducir lo realizado

Desde `/home/diego/tic3`; cada destino debe ser nuevo para evitar sobrescribir resultados:

```bash
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/auditar.py --root Tarea_2/Muestras_para_entrenamiento --out Tarea_2/auditoria_nueva
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/preparar.py --config Tarea_2/entrenamiento_pc/config_solo_prueba.json --audit Tarea_2/auditoria_nueva/auditoria.json --out Tarea_2/preparado_prueba_nuevo --provisional
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/verificar_preproceso.py
Tarea_2/.venv/bin/python -u Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/preparado_prueba_nuevo --out Tarea_2/prueba_breve_nueva --protocol sujeto --smoke
```

El verificador utiliza el manifiesto de la prueba original conservado en `resultados_pc_20261111_01/preparado_solo_prueba`. La prueba breve usa una época DL por modelo y todo el dataset propio disponible. Se etiqueta como `smoke` en configuración, informe y marcador final; no puede sustituir al entrenamiento definitivo.

Instalación reproducible en otro entorno Python 3.12:

```bash
python3.12 -m venv Tarea_2/.venv_reproduccion
Tarea_2/.venv_reproduccion/bin/python -m pip install -r Tarea_2/entrenamiento_pc/requirements-lock.txt
```

## Ejecutar entrenamiento definitivo después de resolver las decisiones

Crear `config_final.json` a partir de `config_pendiente.json`, completar unidades/relojes/identidades y recortes, y establecer `finalized=true`. Elegir sujetos antes de mirar métricas, según cobertura de clases. Con ≥3 sujetos y cobertura suficiente: `test_subjects` y `val_subjects` distintos; el resto entrena. Con solo dos sujetos utilizables: test por un sujeto y validación por capturas del otro, indicando que validación no es independiente por sujeto. No se puede separar íntegramente en tres grupos de sujetos cuando solo hay dos.

```bash
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/preparar.py --config Tarea_2/entrenamiento_pc/config_final.json --audit Tarea_2/auditoria_nueva/auditoria.json --out Tarea_2/preparado_final_nuevo
Tarea_2/.venv/bin/python -u Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/preparado_final_nuevo --out Tarea_2/modelos_por_sujeto_nuevos --protocol sujeto
Tarea_2/.venv/bin/python -u Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/preparado_final_nuevo --out Tarea_2/modelos_azar_captura_nuevos --protocol azar_captura
```

Los ocho modelos comparten exactamente el manifiesto de cada protocolo. El segundo protocolo cumple comparación al azar mediante **capturas completas** estratificadas por actividad; puede compartir personas entre particiones. Se prohíbe repartir ventanas de una misma captura. Todos los transformadores aprenden solo de train; los hiperparámetros clásicos son los originales. DL usa Adam 1e-3, máximo 30 épocas y paciencia 6 sobre `val_loss`, restaurando los mejores pesos; lote 16 por memoria del PC, semilla 42 y operaciones deterministas. Stacking concatena embeddings de 64 y 32 dimensiones y entrena únicamente su cabeza.

## Salidas y futura inferencia

`ventanas.npz` es el dataset consolidado de ventanas XYZ; `manifiesto.csv` relaciona cada una con CSV, hash, captura, sujeto, segmento, filas cero basadas [inicio, fin), actividad y tiempo. `preparacion.json` registra exclusiones y colas descartadas. Los CSV originales permanecen intactos.

Cada entrenamiento guarda particiones, configuración, versiones, orden de las 35 características, pipelines ML joblib, redes .keras, arquitectura, normalización XYZ y límites GAF aprendidos en train. Conserva cinco clases en orden Caminar/Trotar/Correr/Saltar/Quieto; precision/recall/F1 por clase y matrices para train/val/test, accuracy/balanced accuracy/F1 macro y curvas DL. Selecciona el mejor solo por F1 macro de validación. Reporta el tamaño de archivo como almacenamiento del modelo, no RAM de inferencia. La latencia en PC incluye transformación y predicción serial de una ventana, 10 repeticiones tras calentamiento; no sustituye mediciones en Raspberry/ESP32.

Una futura inferencia deberá recibir exactamente (400,3) en g, usar `extraer_caracteristicas` en ese orden con FS=200 y el pipeline guardado; para DL aplicar media/std o GAF guardados sin reajustar. El PAA original divide 400 en 32 tramos con `numpy.array_split` (12/13 muestras), preservando la definición original. El recorte es una política de selección de capturas etiquetadas; en operación se necesita una ventana completa de actividad estable para una comparación equivalente. No se validó aún inferencia en vivo.


## Comandos exactos de las ejecuciones completas

Ejecutados desde `/home/diego/tic3` (los destinos ya existen; para repetir usar destinos nuevos):

```bash
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/preparar.py --config Tarea_2/entrenamiento_pc/config_final_propios.json --audit Tarea_2/resultados_pc_20261111_01/auditoria_completa/auditoria.json --out Tarea_2/resultados_pc_20261111_01/preparado_final_propios
Tarea_2/.venv/bin/python -u Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/resultados_pc_20261111_01/preparado_final_propios --out Tarea_2/resultados_pc_20261111_01/completo_sujeto --protocol sujeto
Tarea_2/.venv/bin/python -u Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/resultados_pc_20261111_01/preparado_final_propios --out Tarea_2/resultados_pc_20261111_01/completo_azar_captura --protocol azar_captura
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/verificar_modelos.py --out Tarea_2/resultados_pc_20261111_01/completo_sujeto
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/verificar_modelos.py --out Tarea_2/resultados_pc_20261111_01/completo_azar_captura
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/comparar.py --subject Tarea_2/resultados_pc_20261111_01/completo_sujeto --random Tarea_2/resultados_pc_20261111_01/completo_azar_captura --out Tarea_2/resultados_pc_20261111_01/entrega
python3 Tarea_2/entrenamiento_pc/normalizar_sensores.py --root Tarea_2/Muestras_para_entrenamiento --out Tarea_2/resultados_pc_20261111_01/sensores_normalizados_montaje_pendiente
```

La normalización de compañeros se ejecutó separadamente antes de terminar el entrenamiento. La selección y los hiperparámetros no se modificaron después de observar test. Para incorporar S01/S02 habrá que confirmar montaje y crear una nueva configuración/ejecución; no se incorporarán automáticamente a estos resultados.
