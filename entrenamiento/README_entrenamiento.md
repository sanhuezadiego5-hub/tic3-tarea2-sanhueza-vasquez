# Enunciado vigente de seis modelos

Desde el 16 de noviembre de 2026 rige `Tarea_2/TIC3_Tarea2_6_modelos_corregido (1).docx`, en lugar del PDF original cuando difieran. Configuración activa: `config_final_6modelos.json`.

RF4 exige SVM, Naive Bayes y Random Forest; RF5 exige CNN sobre GAF, LSTM y CNN+LSTM. KNN y Árbol de Decisión se conservan únicamente como experimentos históricos fuera de la comparación oficial.

El modelo técnico `Stacking` del proyecto concatena los embeddings de CNN y LSTM preentrenadas y congela sus extractores. Se presenta como CNN+LSTM. El documento corregido no define una topología nueva; no se sustituyó esta fusión por una cadena CNN→LSTM ni por la regresión del script 03.

## Entrega vigente

`Tarea_2/resultados_pc_20261116_6modelos_01/entrega/INFORME_FINAL.md` reúne los seis modelos y ambos protocolos. `comparacion_seis_modelos.csv` contiene sus métricas globales y `metricas_por_actividad.csv` las métricas por clase. El identificador `modelo_origen` permite relacionar CNN+LSTM con los artefactos Stacking.

No hubo reentrenamiento el 16 de noviembre: los seis modelos ya habían completado su entrenamiento el 12 de noviembre con cuatro sujetos. La nueva entrega selecciona esos modelos, copia los artefactos sin cambiar pesos y conserva sus hashes en `SELECCION.json`. La selección por validación sigue siendo Naive Bayes por sujeto y Random Forest al azar. Los resultados antiguos de ocho modelos permanecen intactos.

Se conserva el dataset de 540 ventanas, las mismas particiones y transformadores. Train/val/test por sujeto: Diegosan+S02 / S01 / Vichovas. Quieto sigue ausente en validación; ninguna combinación sujeto/actividad alcanza 180 s. Se mantienen el recorte cero, los giros al correr, FS nominal=200 Hz y 400 muestras XYZ en g por ventana; la tasa efectiva ~202 Hz de compañeros continúa documentada sin remuestreo. Ver README_4s.md para detalles de preparación.

RF7 sigue requiriendo exportación a C y prueba de equivalencia, y la Parte B mantiene inferencia y mediciones en Raspberry/ESP32. Esas etapas continúan pendientes: la autorización previa de este trabajo excluye su ejecución por ahora. El cambio de documento no se interpretó como una instrucción para modificar hardware, firmware o red.

## Reproducir la selección realizada

Desde `/home/diego/tic3`, usar una carpeta nueva al repetir:

```bash
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/seleccionar_seis.py --source Tarea_2/resultados_pc_20261112_4s_01 --out Tarea_2/seleccion_seis_nueva --config Tarea_2/entrenamiento_pc/config_final_6modelos.json
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/verificar_modelos.py --out Tarea_2/seleccion_seis_nueva/completo_sujeto
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/verificar_modelos.py --out Tarea_2/seleccion_seis_nueva/completo_azar_captura
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/comparar.py --subject Tarea_2/seleccion_seis_nueva/completo_sujeto --random Tarea_2/seleccion_seis_nueva/completo_azar_captura --out Tarea_2/seleccion_seis_nueva/entrega
```

## Entrenamiento futuro de los seis modelos

El punto de entrada activo `entrenar.py` selecciona por defecto los tres ML vigentes y los tres DL del proyecto. `modelos_ml` permite registrar la selección explícita; la configuración vigente la fija a SVM, NB y RF. Los constructores de KNN/Árbol permanecen disponibles en el módulo original por compatibilidad histórica, pero no se ejecutan en el flujo vigente.

```bash
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/preparar.py --config Tarea_2/entrenamiento_pc/config_final_6modelos.json --audit Tarea_2/resultados_pc_20261112_4s_01/auditoria/auditoria.json --out Tarea_2/preparado_seis_nuevo
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/preparado_seis_nuevo --out Tarea_2/prueba_seis_nueva --protocol sujeto --smoke
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/preparado_seis_nuevo --out Tarea_2/entrenado_seis_sujeto_nuevo --protocol sujeto
Tarea_2/.venv/bin/python Tarea_2/entrenamiento_pc/entrenar.py --prepared Tarea_2/preparado_seis_nuevo --out Tarea_2/entrenado_seis_azar_nuevo --protocol azar_captura
```

Se siguen usando el entorno virtual Python 3.12.14 y las dependencias fijadas en requirements-lock.txt. Los scripts archivados de cada ejecución anterior permiten recuperar el flujo original de ocho modelos; los comandos antiguos que usen el driver actualizado adoptarán el conjunto vigente de seis salvo selección explícita distinta.
