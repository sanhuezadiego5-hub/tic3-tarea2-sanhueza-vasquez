# Registro de instrucciones — Parte A

Etapa: auditoría, preparación y entrenamiento PC. Herramienta: Codex. Decisión: instrucciones aplicadas con adaptación del flujo original para evitar fuga por captura/sujeto.

## Solicitud inicial completa

Actúa como ingeniero experto en Python, procesamiento de señales y Machine Learning. Debes preparar y ejecutar el entrenamiento completo de los ocho clasificadores de la Parte A de mi Tarea 2, trabajando en mi PC.

ANTES DE MODIFICAR CÓDIGO

1. Lee /home/diego/tic3/contexto_tarea2.md. Es nuestra fuente de verdad y está en el directorio inicial de este chat.
2. Lee el enunciado de la Tarea 2 disponible en /home/diego/tic3/Tarea_2.
3. Revisa el README y los códigos existentes en /home/diego/tic3/Tarea_2/ML_TIC3. Debes adaptar y reutilizar esos códigos, conservando las características y arquitecturas exigidas.

ESTADO DEL PROYECTO

La etapa física y la recolección de datos están 100% terminadas. No debes modificar la Raspberry, la ESP32, el firmware ni la configuración de red.

Capturamos aceleración con el BMI270 colocado en la zona lumbar, con la placa vertical y el eje Z hacia atrás. Usamos el WiFi del laboratorio de comunicaciones y TCP.

Los CSV se obtuvieron originalmente en la Raspberry y estarán copiados al PC en:

/home/diego/tic3/Tarea_2/Muestras

El entrenamiento debe ejecutarse en el PC.

ORGANIZACIÓN DE LOS DATOS

Dentro de /home/diego/tic3/Tarea_2/Muestras:
- Diegoan/: capturas propias de aproximadamente 20 segundos.
- Vichovas/: capturas propias de aproximadamente 20 segundos.
- sensores/: capturas de aproximadamente 60 segundos proporcionadas por mi compañero.

Busca los CSV recursivamente dentro de estas tres carpetas y conserva la carpeta y el archivo de origen como metadatos de procedencia.

No deduzcas automáticamente la identidad del sujeto a partir del nombre de la carpeta: contrástala con la columna sujeto y detecta posibles colisiones de identificadores entre procedencias.

Tenemos un dataset crudo mixto:
- Capturas propias de aproximadamente 20 segundos: nominalmente 4000 muestras.
- Capturas de compañeros de aproximadamente 60 segundos: nominalmente 12000 muestras.
- Todas fueron adquiridas a 200 Hz.
- Encabezado: timestamp,sujeto,ax,ay,az,label.
- Aceleración en g; timestamp nominal en milisegundos.
- Actividades: Caminar, Trotar, Correr, Saltar y Quieto.

CONTRATO OBLIGATORIO

- Frecuencia: FS = 200 Hz.
- Ventana: 2 segundos.
- Tamaño: exactamente 400 muestras por ventana.
- Entradas físicas: únicamente ax, ay, az.
- No utilizar giroscopio.
- Mantener la misma definición de ventanas y preprocesamiento para entrenamiento y futura inferencia.

Los scripts originales contienen valores de 50 Hz y ventanas de 100 muestras. Debes localizar y corregir esas suposiciones donde corresponda. No basta con cambiar una constante si otras partes del código dependen de ella.

TRABAJO QUE DEBES REALIZAR

1. Auditar los datos
- Inventariar archivos, sujetos, actividades, procedencias, filas y duraciones.
- Comprobar columnas, valores numéricos finitos, etiquetas y continuidad temporal.
- Detectar archivos duplicados, muestras repetidas, huecos y posibles colisiones de identificadores de sujetos entre nuestras capturas y las de compañeros.
- No inventar identidades ni asumir que dos personas llamadas S01 son la misma.
- No exigir 4000 filas a los archivos de 60 segundos.
- Excluir las pruebas técnicas identificadas como NO ENTRENAR.
- Guardar un informe de auditoría y documentar cualquier exclusión.

2. Preparar el dataset
- Conservar intactos los CSV originales.
- Consolidar manteniendo la procedencia, el sujeto y la identidad de cada captura.
- Implementar un recorte de transiciones explícito, configurable y documentado. Si falta información indispensable para decidirlo, pregúntame y avanza mientras tanto con las tareas independientes.
- Crear ventanas de 400 muestras consecutivas.
- No formar ventanas cruzando archivos, sujetos, actividades, recortes o huecos temporales.
- Descartar los segmentos incompletos sin rellenarlos ni interpolar datos para fabricar ventanas.
- Documentar el paso entre ventanas y cualquier solapamiento.
- Guardar los datos preparados y un manifiesto que permita rastrear cada ventana hasta su CSV original.

3. Evitar fuga de información
- Separar entrenamiento, validación y prueba por sujeto siempre que los sujetos disponibles lo permitan.
- Mantener todas las ventanas de una misma captura en una sola partición.
- No repartir aleatoriamente ventanas solapadas entre entrenamiento y prueba.
- Si no hay sujetos suficientes, utilizar una alternativa por capturas y explicar sus límites.
- Usar las mismas particiones para comparar los ocho modelos.
- Ajustar escaladores, normalizaciones y parámetros aprendidos de transformación únicamente con entrenamiento.
- No utilizar el conjunto de prueba para seleccionar hiperparámetros ni épocas.

4. Entrenar los ocho clasificadores
Reutiliza principalmente:
- ML_TIC3/1_raspberry/entrenamiento/01_clasificadores_clasicos.py
- ML_TIC3/1_raspberry/entrenamiento/02_clasificadores_deep.py

Los cinco modelos ML son:
- Naive Bayes.
- Árbol de decisión.
- Random Forest.
- SVM.
- KNN.

Los tres modelos DL son:
- CNN con representación GAF.
- LSTM.
- Stacking CNN + LSTM implementado en el proyecto.

Contrasta esta lista con el enunciado antes de entrenar. La regresión LSTM del script 03 no reemplaza ninguno de estos ocho clasificadores. No ejecutes todavía la exportación para ESP32 ni el despliegue de inferencia.

5. Evaluar y guardar resultados
- Accuracy, balanced accuracy y F1 macro.
- Precision, recall y F1 por actividad.
- Matrices de confusión con el mismo orden de clases.
- Curvas de entrenamiento y validación para DL.
- Tiempos de entrenamiento e inferencia por ventana.
- Modelos, transformadores, orden de características, etiquetas y configuración completa del preprocesamiento.
- Tabla comparativa de los ocho modelos y un informe que explique resultados, desbalances y limitaciones.

REPRODUCIBILIDAD Y ENTREGA

Usa un entorno virtual del proyecto, semillas documentadas y dependencias registradas. Comprueba los recursos del PC y utiliza GPU si está disponible y es compatible; si no, entrena en CPU.

Organiza los resultados en una carpeta propia bajo /home/diego/tic3/Tarea_2, sin sobrescribir los datos crudos ni resultados anteriores.

Primero realiza una prueba breve del flujo para detectar errores y después ejecuta los entrenamientos completos. No presentes una prueba rápida como entrenamiento definitivo.

Al terminar, actualiza contexto_tarea2.md con las decisiones y resultados reales, e indica los comandos exactos para reproducir el proceso.

No te limites a proponer un plan: inspecciona los archivos, adapta el código, verifica el preprocesamiento y ejecuta el trabajo autorizado. Si los CSV todavía no están copiados o falta información indispensable, indícalo sin inventar datos ni usar el dataset sintético de ejemplo como sustituto.

## Aclaraciones del usuario aplicadas

No recortar transiciones: las capturas comenzaron durante el movimiento. Correr contiene giros de ida/vuelta sin marcas temporales. Se mantienen y se documentan. El usuario confirma unidades m/s² para S01/S02 y conversión a g mediante división por 9.80665; conservar seis columnas en copias normalizadas. S01/S02 son personas distintas de Diegosan/Vichovas. Su montaje lumbar/orientación no se puede garantizar aún: quedan excluidos de entrenamiento hasta confirmarlo. Se continúa entrenamiento completo con las capturas propias elegibles.


## Confirmación posterior — 12 de noviembre de 2026

Usuario: «Los sujetos S01 y S02 usaron la misma orientación que nosotros.»

Decisión aplicada: habilitar sensores, mantener conversión a g y recorte cero; repetir entrenamientos de los ocho modelos por sujeto y al azar, en una carpeta nueva. Train Diegosan/S02, validación S01 y test Vichovas por cobertura de clases; Quieto no está disponible en validación.


## Cambio de enunciado — 16 de noviembre de 2026

Usuario: «El enunciado de la tarea de los modelos a usar cambió, el instructivo a seguir es el adjunto.» Adjunto encontrado en Tarea_2/TIC3_Tarea2_6_modelos_corregido (1).docx. Decisión: adoptar RF4 (SVM, Naive Bayes, RF) y RF5 (CNN GAF, LSTM, CNN+LSTM); excluir KNN/Árbol de la comparación oficial; preservar la fusión de embeddings existente como CNN+LSTM; seleccionar los artefactos ya entrenados sin reajustar modelos ni ejecutar exportación/hardware.
