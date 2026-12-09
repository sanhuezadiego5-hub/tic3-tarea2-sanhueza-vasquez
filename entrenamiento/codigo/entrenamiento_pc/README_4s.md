# Entrenamiento con cuatro sujetos — 12 de noviembre de 2026

Configuración: `config_final_4s.json`. La confirmación del usuario resuelve la exclusión previa de S01/S02 por orientación. Se incorporan las 32 capturas de Diegosan, Vichovas, S01 y S02. Los resultados iniciales con dos sujetos se conservan en `resultados_pc_20261111_01`.

## Datos y particiones

217.284 muestras originales; 540 ventanas de 400×3 (216.000 muestras utilizadas). Se descartan 1.284 muestras de colas incompletas, sin rellenar ni interpolar. Todas las ventanas conservan procedencia, archivo, hash, sujeto, actividad, segmento e índices de filas en `preparado/manifiesto.csv`.

FS nominal 200 Hz, ventana 2 s/400 muestras, paso 400, sin solapamiento ni recorte de bordes. Los giros durante Correr permanecen sin recorte por falta de marcas temporales. Las únicas entradas físicas son ax/ay/az; no se rota, filtra ni elimina gravedad.

S01/S02: dividir ax/ay/az por 9.80665 para pasar de m/s² a g. Se usa `t_s` para comprobar continuidad, además de seq; límites de paso temporal 2,5–7,5 ms. Su frecuencia efectiva es ~202 Hz frente al nominal 200 Hz; no se remuestrea ni se reescribe automáticamente el reloj. Los originales quedan intactos. Las copias normalizadas de seis columnas usan timestamp=t_s×1000, con manifiesto de correspondencia uno a uno de filas; no se usan timestamps de llegada TCP para declarar huecos físicos.

- Por sujeto: train Diegosan+S02, 300 ventanas; validación S01, 120; prueba Vichovas, 120. Sujetos y capturas disjuntos en las tres particiones.
- Al azar por capturas completas: train 360, validación 90, prueba 90; estratificado por actividad, semilla 42. No se separa una captura entre particiones; puede compartir personas.

Solo Diegosan y Vichovas tienen Quieto. Es imposible tener esta clase en tres grupos de sujetos disjuntos. S01 tiene cuatro clases y se elige como validación por esa cobertura; Quieto falta en validación. F1 macro conserva cinco clases (máximo 0,8 en esa validación), mientras balanced accuracy promedia las clases presentes. Validación no permite seleccionar comportamiento en Quieto. Train y test sí contienen cinco clases. La selección se decidió antes de evaluar los modelos nuevos, sin cambiar los hiperparámetros previos; Vichovas ya fue evaluado en la ejecución anterior y no es un holdout nunca observado.

Ningún sujeto/actividad alcanza los 180 s de adquisición de la pauta; incorporar compañeros no resuelve ese requisito. Esta ejecución es una única partición por sujeto, sin validar todas sus combinaciones.

## Modelos y reproducibilidad

Se reutilizan las 35 características y los cinco clasificadores originales de 01, y las arquitecturas GAF 32×32×3, CNN, LSTM 64/32 y fusión de embeddings congelados de 02. No se ejecuta 03, exportación C/TFLite ni despliegue. Mismos hiperparámetros que la ejecución previa: Adam 1e-3, máximo 30 épocas DL, paciencia 6 de val_loss, restaurando mejores pesos; lote 16 y semilla 42. Operaciones TensorFlow deterministas en CPU; dos hilos intra y uno inter.

Los ocho modelos comparten exactamente las particiones de cada protocolo. Los escaladores, media/std y límites GAF se ajustan solo con train. La mejor validación selecciona modelo; test no selecciona épocas ni hiperparámetros. Se guardan modelos, transformadores, características, etiquetas, configuración, código, versiones, métricas por actividad, matrices, curvas, tiempos e información de tamaños de archivo. La latencia en PC incluye transformación y predicción serial de una ventana, con calentamiento y 10 repeticiones. No representa latencia en Raspberry/ESP32 ni el tamaño del archivo representa RAM.

## Comandos de esta ejecución

Desde `/home/diego/tic3`. Estos destinos corresponden a la ejecución registrada; para repetir deben sustituirse por una carpeta nueva. El flujo impide sobrescribir destinos existentes.

```bash
python3 Tarea_2/entrenamiento_pc/auditar.py --root Tarea_2/Muestras_para_entrenamiento --out Tarea_2/resultados_pc_20261112_4s_01/auditoria
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/preparar.py --config Tarea_2/entrenamiento_pc/config_final_4s.json --audit Tarea_2/resultados_pc_20261112_4s_01/auditoria/auditoria.json --out Tarea_2/resultados_pc_20261112_4s_01/preparado
python3 Tarea_2/entrenamiento_pc/normalizar_sensores.py --root Tarea_2/Muestras_para_entrenamiento --out Tarea_2/resultados_pc_20261112_4s_01/sensores_normalizados --montaje-confirmado
Tarea_2/.venv/bin/python -u Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/resultados_pc_20261112_4s_01/preparado --out Tarea_2/resultados_pc_20261112_4s_01/smoke_sujeto --protocol sujeto --smoke
Tarea_2/.venv/bin/python -u Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/resultados_pc_20261112_4s_01/preparado --out Tarea_2/resultados_pc_20261112_4s_01/completo_sujeto --protocol sujeto
Tarea_2/.venv/bin/python -u Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/resultados_pc_20261112_4s_01/preparado --out Tarea_2/resultados_pc_20261112_4s_01/completo_azar_captura --protocol azar_captura
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/verificar_modelos.py --out Tarea_2/resultados_pc_20261112_4s_01/completo_sujeto
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/verificar_modelos.py --out Tarea_2/resultados_pc_20261112_4s_01/completo_azar_captura
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/comparar.py --subject Tarea_2/resultados_pc_20261112_4s_01/completo_sujeto --random Tarea_2/resultados_pc_20261112_4s_01/completo_azar_captura --out Tarea_2/resultados_pc_20261112_4s_01/entrega
```

Entorno virtual: `Tarea_2/.venv` con Python 3.12.14; dependencias fijadas en `requirements-lock.txt` y también en cada entrenamiento. Para otro entorno:

```bash
python3.12 -m venv Tarea_2/.venv_reproduccion
Tarea_2/.venv_reproduccion/bin/python -m pip install -r Tarea_2/entrenamiento_pc/requirements-lock.txt
```
