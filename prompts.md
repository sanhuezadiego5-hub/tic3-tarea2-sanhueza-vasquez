# Registro consolidado de prompts del grupo

Los tres registros adjuntos se incorporan completos y sin reescribir su contenido. Cada sección conserva el archivo original, sus prompts literales y las notas de herramienta, resultado y uso. Las clasificaciones por Parte A/B1/B2 se mantienen tal como aparecen en dichos registros.

## Parte A — entrenamiento de modelos

Fuente: `Parte_A_Entrenamiento_Modelos.md`.

# Parte A — Entrenamiento de los modelos: registro de prompts

Este registro reúne el prompt inicial adjunto y los mensajes posteriores del
usuario que solicitaron trabajo o cambiaron sus requisitos durante esta
conversación. Para la organización solicitada, todos se adscriben a la misma
etapa académica: **Parte A, entrenamiento de los modelos**. En las notas se
indica el tema técnico concreto cuando ayuda a explicar el resultado. El texto
dentro de cada bloque se conserva tal como está disponible en el mensaje; no se
corrigen faltas de ortografía. Las respuestas de aclaración también se incluyen
porque modificaron decisiones de implementación.

**Herramienta/modelo de IA:** Codex, modelo GPT-6 para esta conversación. No hay
en el historial evidencia de que se usara otro modelo de IA. ESP-IDF, esptool,
Python, SSH y el shell se citan como herramientas de ejecución/verificación, no
como modelos de IA.

## 1. Solicitud inicial: Parte A, auditoría, preprocesamiento y entrenamiento

**Etapa:** Parte A, entrenamiento en PC. La solicitud original habla de ocho
clasificadores; posteriormente el usuario actualizó el enunciado y dejó seis
modelos obligatorios.

**Origen:** archivo adjunto `Pasted text.txt`.

**Prompt literal:**

```text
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
```

**Herramienta/modelo:** Codex (GPT-6).

**Resultado y uso del código:** se auditaron y prepararon datos, se adaptaron
scripts existentes y se ejecutó el entrenamiento en PC. El historial del
proyecto registra resultados completos de ocho modelos y, luego de incorporar
el enunciado corregido, selección de los seis artefactos obligatorios ya
entrenados. El código se reutilizó y ajustó; los modelos se entrenaron y
guardaron. La petición de ocho modelos quedó supersedida para la entrega por la
instrucción posterior de seis modelos.

## 2. Aclaración de recorte de transiciones

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico:** criterio de
preprocesamiento y ventaneo.

**Prompt literal:**

```text
No debes quitar trancisiones, las muestras se empezaron a tomar todas cuando ya estábamos haciendo el movimiento. Solamente en la de correr, cambiábamos el sentido en el cual corríamos, hacíamos ida y vuelta, puede que ahí haya habido un momento de transición
```

**Herramienta/modelo:** Codex (GPT-6).

**Resultado y uso del código:** se eliminó el recorte automático de la decisión
de preprocesamiento; se conservó el contenido original y se documentó la
excepción posible de cambio de sentido en Correr. Esta respuesta cambió el
requisito de recorte del prompt inicial. No se generó código directamente en
este mensaje.

## 3. Confirmación de unidades, identidad y orientación de S01/S02

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico:** incorporación
de capturas de compañeros y consistencia del preprocesamiento.

**Prompt literal** (se conserva el texto tal como figura en el mensaje recibido,
incluidos el inicio «obre» y el formato de las unidades):

```text
obre la unidad de aceleración: "Sí, lo confirmo. Como los datos de S01 y S02 marcan cerca de $9,8$ en reposo, están en $m/s^2$. En el script de preprocesamiento dividiremos sus columnas $a_x, a_y, a_z$ por $9,80665$ para estandarizarlos a fuerzas $g$, igualando la escala de nuestras capturas (que marcan $\sim 1$ en reposo). Además, filtraremos sus 19 columnas para conservar solo las 6 requeridas."Sobre la identidad de los sujetos: "Sí, S01 y S02 corresponden a las capturas de nuestros compañeros, por lo que son sujetos completamente distintos a nosotros (Diegosan y Vichovas)."Sobre la orientación lumbar: "Nosotros usamos el montaje en la zona lumbar con el eje Z apuntando hacia atrás. Sin embargo, no puedo garantizar que S01 y S02 hayan usado exactamente la misma orientación y posición. Necesito confirmar este dato con ellos antes de entrenar, ya que si tenían el sensor rotado o en el pecho, la mezcla de datos confundirá a la red neuronal y romperá la regla de consistencia (RF3)."
```

**Herramienta/modelo:** Codex (GPT-6).

**Resultado y uso del código:** quedaron confirmadas las unidades m/s² para
S01/S02, la conversión a g mediante división por 9,80665, el filtrado de las
19 columnas a las seis requeridas y que esos sujetos son distintos de
Diegosan/Vichovas. La orientación quedó pendiente en ese mensaje y se aclaró en
el siguiente. Código de conversión/preprocesamiento ajustado con esas
decisiones.

## 4. Instrucción de enunciado corregido: seis modelos

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico:** selección de
modelos y alcance de la entrega.

**Prompt literal:**

```text
El enunciado de la tarea de los modelos a usar cambió, el instructivo a seguir es el adjunto.
```

**Adjunto referido por el usuario:** `TIC3_Tarea2_6_modelos_corregido (1).docx`.

**Herramienta/modelo:** Codex (GPT-6).

**Resultado y uso del código:** el documento reemplazó los requisitos previos
que cambiaban. El proyecto documenta seis clasificadores obligatorios: SVM,
Naive Bayes, Random Forest, CNN-GAF, LSTM y CNN+LSTM (Stacking). KNN y Árbol de
Decisión quedaron fuera. Se reutilizaron los artefactos existentes; no se
volvieron a entrenar ni se cambiaron sus pesos o métricas. Código ajustado para
la integración/entrega conforme al nuevo enunciado.

## 5. Confirmación de orientación de S01/S02

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico:** compatibilidad
de orientación entre sujetos.

**Prompt literal:**

```text
Los sujetos S01 y S02 usaron la misma orientación que nosotros.
```

**Herramienta/modelo:** Codex (GPT-6).

**Resultado y uso del código:** se confirmó que las capturas de compañeros
comparten montaje lumbar y eje Z hacia atrás. Se habilitó su uso conjunto bajo
la misma convención de ejes; no hubo un cambio de firmware por esta aclaración.

## 6. Solicitudes repetidas de regrabación ante fallo de sensor

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico mencionado en el
prompt:** firmware de ESP32 y diagnóstico del BMI270.

**Prompt literal — primera aparición:**

```text
Graba el firmware de nuevo me está dando fallo de snesor
```

**Herramienta/modelo:** Codex (GPT-6); herramientas de ejecución usadas durante
el trabajo: ESP-IDF/esptool por USB.

**Resultado y uso del código:** se volvió a grabar la aplicación B1/B2 existente
en la ESP32-S3, conservando tabla de particiones y modelo. El hash fue
verificado por esptool; en esa primera revisión, el sensor aún no se había
confirmado por monitor serie.

**Prompt literal — repetición del usuario:**

```text
Graba el firmware de nuevo me está dando fallo de snesor
```

**Herramienta/modelo:** Codex (GPT-6); ESP-IDF/esptool por USB.

**Resultado y uso del código:** se continuó el diagnóstico con la ESP conectada
por USB y la red del laboratorio. Más adelante se identificó el origen del
falso fallo de sensor en el manejo de buffers de salida del modo continuo; el
firmware se ajustó, compiló y volvió a grabar. Código ajustado y usado en la
imagen verificada.

## 7. Bloqueo de GUI y pérdida de muestras

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico mencionado en el
prompt:** transmisión de muestras e inferencia continua en ESP32.

**Prompt literal:**

```text
La gui se queda pegada y deja de recibir muestras y me sale esperando 400 muestras. Hay un problema con la transmisión de los datos. Arréglalo
```

**Herramienta/modelo:** Codex (GPT-6); ESP-IDF/esptool, monitor serie y API del
receptor Raspberry para verificar.

**Resultado y uso del código:** se detectó que, ante TCP lento y ambos buffers
ocupados, el modo continuo podía marcar una falta de buffer como fallo de
sensor y detener adquisición. Se ajustó el firmware para omitir ventanas
afectadas y reanudar en el siguiente límite de 200 muestras; las capturas
finitas conservan el error explícito. Se reinició el contador de secuencia al
comenzar captura. Código modificado, compilado y grabado en la ESP. El monitor
confirmó BMI270 inicializado y conexión al Wi-Fi del laboratorio.

## 8. Reporte de lentitud y cortes

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico mencionado en el
prompt:** rendimiento y continuidad de inferencia.

**Prompt literal:**

```text
Ahora funciona pero va lento y aveces se corta
```

**Herramienta/modelo:** Codex (GPT-6).

**Resultado y uso del código:** el mensaje reportó mejora parcial y cortes
intermitentes. El desarrollo previo incluye cambios de continuidad y descarte
contabilizado de ventanas no procesadas; el historial visible no permite
atribuir un cambio independiente y exclusivo a esta frase. No se afirma una
medición de rendimiento sostenido a partir de este reporte.

## 9. Regresión de fallo de sensor tras ajuste

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico mencionado en el
prompt:** diagnóstico tras cambio de firmware.

**Prompt literal:**

```text
Que hiciste, ahora dejód de funcionar y me aparece de nuevo fallo de sensor
```

**Herramienta/modelo:** Codex (GPT-6); monitor serie, API Raspberry y análisis
de fuente C.

**Resultado y uso del código:** se verificó el arranque del BMI270 y su CHIPID
`0x24`; la evidencia apuntó a una parada por falta de buffer en la ruta TCP,
no a una avería de inicialización del sensor. Se corrigió el modo continuo
para saltar la ventana comprometida y continuar. El código corregido se compiló
y grabó; el usuario confirmó después que volvió a funcionar.

## 10. Conexión física y red de laboratorio

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico mencionado en el
prompt:** conexión ESP32–Raspberry y preparación de flasheo.

**Prompt literal:**

```text
Conecté la esp al usb y estoy en wl wifi LAB SISTEMAS DE COMUNICACIONES
```

**Herramienta/modelo:** Codex (GPT-6); shell, ESP-IDF/esptool, monitor serie y
consultas de estado al receptor.

**Resultado y uso del código:** se detectó la ESP por USB, se usó el perfil de
Wi-Fi del laboratorio y se compiló/grabó la imagen B1/B2. El monitor verificó
inicialización del BMI270 y asociación a `LAB.SISTEMAS DE COMUNICACIONES`. No
se generó código a partir de este mensaje; habilitó las verificaciones físicas.

## 11. Confirmación de funcionamiento

**Etapa:** Parte A, entrenamiento de los modelos. **Tema:** confirmación del
funcionamiento reportada por el usuario.

**Prompt literal:**

```text
Ahora está funcionando
```

**Herramienta/modelo:** Codex (GPT-6).

**Resultado y uso del código:** confirmación del usuario después del cambio de
firmware. No solicitó una modificación nueva ni generó código.

## 12. Cierre de GUI durante inferencia ESP

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico mencionado en el
prompt:** GUI PyQt6 e inferencias de ESP32.

**Prompt literal:**

```text
Cuando hago la inferencia en la esp se me cierra la GUI, arréglalo
```

**Herramienta/modelo:** Codex (GPT-6); SSH, lectura de logs de sesión, PyQt6
offscreen y API Raspberry.

**Resultado y uso del código:** el log indicó que un resultado Quieto llevaba
`confidence=None` y `decision_score=None`; la GUI intentaba formatear el
segundo valor como decimal y PyQt cerraba la aplicación por la excepción del
slot. Se conservó la GUI personalizada, se mostró `—` cuando no había margen y
se agregó captura/log de excepciones inesperadas. Código ajustado y desplegado
en la Raspberry de laboratorio; la prueba de regresión y el smoke test
offscreen pasaron.

## 13. La GUI vuelve a cerrarse al reabrir

**Etapa:** Parte A, entrenamiento de los modelos. **Tema técnico mencionado en el
prompt:** persistencia de la corrección de GUI.

**Prompt literal:**

```text
Y luego de que se me cierre la gui no me deja abrirla de nuevo, se abre un segundo y se cierra
```

**Herramienta/modelo:** Codex (GPT-6); revisión de logs del escritorio,
respaldo de la versión instalada y pruebas PyQt6 offscreen.

**Resultado y uso del código:** el registro confirmó el mismo `TypeError` en
el caso `Quieto` sin probabilidad ni margen. Se restauró como base la GUI
personalizada desde su respaldo y se aplicó el arreglo específico además del
manejo defensivo de excepciones. La ruta instalada y el archivo local del
proyecto quedaron sincronizados; el escenario de regresión pasó.

## 14. Solicitud de este archivo

**Etapa:** Parte A, entrenamiento de los modelos. **Tema:** documentación del
uso de IA durante la tarea.

**Prompt literal:**

```text
Necesito que me des un Archivo.md, que consolide todos los prompts usados por el
grupo durante el desarrollo de la tarea (Esta conversación). Para
cada prompt debe indicarse:
o Etapa o actividad a la que corresponde (ej. "Parte A entrenamiento, parte B1 inferencia en la raspi o parte B2 inferencia en la esp").
o El prompt tal como fue escrito (texto completo, sin editar a posteriori).
o Herramienta/modelo de IA utilizado.
o Una breve nota de qué resultado dio y si el código generado se usó tal cual, se ajustó, o
se descartó.
```

**Herramienta/modelo:** Codex (GPT-6).

**Resultado y uso del código:** este mismo archivo es el resultado solicitado;
no se generó código de la tarea a partir de este prompt.

## Alcance y limitaciones del registro

Los textos literales se transcribieron desde el archivo adjunto disponible y
los mensajes de usuario visibles en esta conversación, incluidas aclaraciones,
repeticiones y confirmaciones que afectaron el desarrollo. El historial no
identifica un modelo de IA diferente de Codex GPT-6. Las notas de resultados
resumen lo que consta en el proyecto y en las verificaciones disponibles; no
atribuyen resultados a un prompt individual cuando el historial no permite
separarlos con certeza.

## Parte B1 — inferencia Raspberry Pi

Fuente: `prompts_parte_b1_inferencia_raspi.md`.

# Prompts de la Parte B1 — inferencia en Raspberry Pi

Este archivo reúne los prompts y mensajes operativos de esta conversación, dedicada a la inferencia en tiempo real en Raspberry Pi. Se excluyen los prompts de Parte A y Parte B2. Los textos se conservan tal como aparecen en el historial, incluidos errores de escritura, formato y repeticiones.

**Herramienta/modelo utilizado:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

En cada entrada se indica el resultado documentado y si el código se integró, se ajustó o no correspondía generar código.

## 1. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
Actúa como un ingeniero experto en Python, despliegue de modelos de Machine Learning/Deep Learning (Edge AI) y sistemas IoT. Esta es una conversación nueva dedicada exclusivamente a la **Parte B1: Inferencia en tiempo real en Raspberry Pi** (no abordaremos todavía la inferencia dentro del ESP32).

**Paso 0 — Lectura obligatoria de contexto y auditoría:**
Antes de escribir o modificar código, revisa los siguientes archivos en este PC con Ubuntu:
1. `contexto_tarea2.md` en el directorio de trabajo.
2. El enunciado oficial actualizado (`TIC3_Tarea2_6_modelos_corregido (1).docx`).
3. Los scripts de entrenamiento, el informe oficial de los 6 modelos (`resultados_pc_20261116_6modelos_01/entrega/INFORME_FINAL.md`) y los artefactos guardados de la Parte A: SVM, Naive Bayes y Random Forest (`.joblib`), más CNN sobre GAF, LSTM y CNN+LSTM (`.keras`), junto con sus escaladores, transformaciones o parámetros de preprocesamiento.

**Acceso y despliegue por SSH en la Raspberry Pi:**
Tienes acceso por SSH a mi Raspberry Pi. Antes de modificar los scripts:
- Verifica y compara las versiones de Python y librerías críticas (`scikit-learn`, `joblib`, `numpy`, `scipy`, `tensorflow`/`keras`, `PyQt6`) entre este PC y la Raspberry Pi para detectar y resolver cualquier incompatibilidad al cargar los modelos.
- Ubica el proyecto de recepción TCP y la GUI en la Raspberry Pi, y copia mediante SCP/SSH los 6 modelos entrenados junto con sus artefactos de preprocesamiento a un directorio ordenado dentro de la Raspi.

**Requisitos a implementar en la Raspberry Pi:**
La Raspberry Pi recibe un flujo continuo de aceleraciones (ax, ay, az) a 200 Hz desde la ESP32 mediante TCP. Modifica el script de recepción y la interfaz gráfica para integrar la inferencia en tiempo real cumpliendo exactamente con lo siguiente:

1. **Buffer circular y traslape (Requisito RF8):** Implementa un buffer que acumule los datos en tiempo real. Para cumplir la regla de "ventana de 2 segundos, pero una predicción por segundo", el código debe extraer las últimas **400 muestras** del buffer cada vez que lleguen **200 muestras nuevas** (traslape del 50%).
2. **Pipeline de inferencia consistente:** Crea una función o módulo que tome cada ventana de `(400, 3)`, aplique exactamente el mismo preprocesamiento, escalado, extracción de características o transformación GAF utilizados en la Parte A, y ejecute el modelo cargado para obtener la clase predicha, la confianza y el tiempo de inferencia en milisegundos. Además, registra el consumo de memoria de cada modelo en la Raspberry Pi para la comparación del RF12.
3. **Actualización de la GUI en PyQt6 (Requisito RF11):** Agrega un selector que permita escoger y cargar uno de los 6 modelos a la vez (indicando siempre cuál está activo) y deja contemplado el selector de destino de inferencia (por ahora activo en Raspberry Pi). La GUI debe actualizar y mostrar en vivo: la gráfica de la señal, la actividad predicha, la confianza de la predicción y el tiempo de inferencia (en ms).
4. **Arquitectura no bloqueante:** Aísla la recepción TCP, la carga del modelo y el cálculo de inferencia fuera del hilo principal de la GUI (por ejemplo, usando `QThread` o workers) para evitar que la interfaz se congele.

Comienza leyendo `contexto_tarea2.md`, inspeccionando los 6 modelos locales y verificando el entorno de la Raspberry Pi por SSH. Entrégame primero un breve diagnóstico de compatibilidad de versiones y el plan de modificación de archivos antes de aplicar los cambios.
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se implementó la inferencia en Raspberry con buffer 400/200, seis modelos, canalización de preprocesamiento, métricas y GUI PyQt6 separada del receptor. La implementación se usó con ajustes durante integración; verificación software reportada de 120 predicciones idénticas por modelo y 22 pruebas aprobadas. Prueba física en vivo quedó pendiente.

## 2. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
Ya está lista la raspi para hacer ssh. Procede
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se inició auditoría y despliegue remoto en Raspberry. No generó código aislado; habilitó la ejecución del plan B1.

## 3. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
Está conectada al pc
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Confirmación de acceso físico/red; permitió continuar por SSH. Sin código.

## 4. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
La esp32 está conectada por usb al pc
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Dato de hardware para preparar acciones de firmware; en la etapa B1 no se implementó inferencia en la ESP. Sin código.

## 5. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
Ya ejecuté el comando en mi raspi. La prueba física la haré después, actualiza el contexto con lo realizado hasta ahora y luego cuando realice las pruebas físicas vuelve a actualizarlo. Te avisaré cuando lleve a cabo las pruebas
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se actualizó el contexto con despliegue y pruebas software, dejando la validación física pendiente. Cambio documental, no código.

## 6. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
Ya reinicié el servicio `tic3-imu.service` en la Raspberry Pi; únicamente dejaré las pruebas físicas en vivo para más adelante. Por ahora damos por cerrada la implementación de software de la Parte B1 para avanzar a la siguiente etapa en un chat nuevo.

Antes de cambiar de conversación, actualiza `contexto_tarea2.md` para dejar registrado el estado exacto del proyecto:
1. Que la Parte B1 quedó 100% implementada, verificada por software (6 modelos con 120 predicciones idénticas a PC, buffer 400/200, GUI PyQt6 en proceso separado, 22 pruebas aprobadas y ESP32 grabada con transporte continuo a 200 Hz) y con `tic3-imu.service` ya reiniciado, quedando pendiente únicamente la validación física en vivo con el hardware.
2. Las rutas exactas en la Raspberry Pi y en este PC, la configuración del servicio `tic3-imu.service`, la estructura de la GUI PyQt6 y el protocolo/formato de paquetes TCP actual del firmware de la ESP32.
3. La tabla de latencias (2,4–33,1 ms) y consumo de RAM medidos en la Raspberry Pi para cada uno de los 6 modelos (tomados de `inferencia/README.md`).
4. Que el siguiente paso en un chat nuevo es exclusivamente la Parte B2: exportación de los 6 modelos a C (script 05), verificación de equivalencia C/Python con `prueba_pc`, inferencia dentro de la ESP32 transmitiendo clase, confianza y tiempo, carga de un modelo a la vez desde la GUI y selección de destino Raspberry Pi / ESP32.

Confírmame cuando `contexto_tarea2.md` quede actualizado.
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se actualizó el contexto con cierre de software B1, métricas, rutas y requisitos para B2. El código B1 se consideró implementado; solo quedó pendiente prueba física.

## 7. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
Ahora haré las pruebas físicas con la raspi, dame el paso a paso para hacerlo
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se dieron instrucciones de prueba física paso a paso. No solicitó cambios de código.

## 8. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
¿Esto mismo sería la inferencia no?
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se aclaró que ejecutar la inferencia en vivo con los datos del sensor era precisamente la validación física B1. Sin código.

## 9. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
¿Ya no usamos la misma GUI que usábamos para la tarea anterior?
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se explicó la diferencia entre GUI de adquisición web y GUI PyQt6 de inferencia B1. Sin código.

## 10. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
Me aparece sin esp conectada ¿Puede deberse al firmware? Ahora mismo estoy en el wifi LAB SISTEMAS DE COMUNICACIONES
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se diagnosticó configuración/red/firmware y se identificó el perfil de laboratorio deshabilitado en la imagen desplegada; se regrabó firmware con perfil de laboratorio habilitado y se verificó conexión. Firmware ajustado, no descartado.

## 11. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
La ESP está conectada por usb al pc por si hay que cambiar
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se utilizó como disponibilidad para flasheo de firmware; cambió la imagen de la ESP y se verificó conexión.

## 12. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
Me dice la GUI que hay fallo de sensor puede deberse a la batería de la esp?
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se revisó el estado del sensor y se recomendó aislar alimentación/conexión. Luego se identificó un fallo de sensor tras varios cambios de modelo; código no fue la causa demostrada.

## 13. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
por batería. La ESP funcionó bien unos tres modelosy luego falló
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se registró que funcionó con batería y falló tras varios modelos; se recomendó comprobar por USB. No generó código.

## 14. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
Dejé una GUI nueva en mi raspi, cambié el archivo imu_gui_qt.py. Arregla iniciar_gui.sh para que se inicie mi gui nueva en vez de la antigua. Luego actualiza el contexto si es necesario
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se constató que el lanzador anterior apuntaba al archivo de GUI nuevo; se creó `/home/raccoon/tic3/iniciar_gui.sh`, se actualizó el acceso directo y el contexto. La GUI del usuario se preservó; lanzador usado tal cual tras crearlo.

## 15. Parte B1 — inferencia en Raspberry Pi

**Prompt original:**

~~~~text
No está funcionando iniciar_gui, arréglalo
~~~~

**Herramienta/modelo:** OpenAI Codex, aplicación Codex. El registro no expone el modelo exacto para cada turno; el modelo activo en esta conversación es GPT-6.

**Resultado y uso:** Se encontró que `pyqtSignal` se usaba sin importarlo. Se añadió el import en el archivo de GUI de la Raspberry y se verificó carga y renderizado offscreen. Código generado ajustado sobre la GUI existente; no se reemplazó la interfaz.

## Nota de alcance

Las notas resumen lo registrado en `contexto_tarea2.md` y las comprobaciones de esta conversación. Las confirmaciones operativas se incluyen junto con los pedidos de implementación porque guiaron el despliegue y las pruebas de la Parte B1.

## Parte B2 — inferencia ESP32

Fuente: `Prompts_Parte_B2_ESP.md`.

# Registro de prompts de IA — Parte B2 (ESP)

## Alcance y atribución

Este registro consolida los prompts del usuario que aparecen en esta
conversación, todos correspondientes a la Parte B2 de la tarea de inferencia
en la ESP, en orden cronológico. Las etiquetas de etapa detallan la actividad
específica dentro de B2. No incluye conversaciones externas ni
prompts internos de herramientas que no sean visibles en el historial.
Los textos de la sección «Prompt literal» se reproducen tal como se recibieron,
incluidas erratas, mayúsculas y formato. Se atribuye la asistencia a **OpenAI
Codex, modelo de la familia GPT-6**; la versión concreta del modelo no se expone
en el registro disponible. Para la implementación se utilizaron herramientas
locales de terminal, ESP-IDF/esptool, Python, SSH y edición de archivos. No se
utilizó un modelo de IA distinto para las respuestas documentadas aquí.

## 1. Definición y alcance inicial de B2

**Etapa:** Parte B2 — exportación de seis modelos, inferencia local ESP32,
integración con Raspberry Pi y evaluación.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6); análisis y trabajo sobre
archivos locales, firmware y servicios remotos autorizados.

**Prompt literal:**

~~~~text
Actúa como un ingeniero experto en sistemas embebidos (C/C++ para ESP32), TinyML/Edge AI, Python (PyQt6) y comunicaciones TCP/IoT. Esta es una conversación nueva dedicada exclusivamente a la **Parte B2: exportación de los 6 modelos a C, validación `prueba_pc`, inferencia local dentro del ESP32, carga de un modelo a la vez desde la GUI y tabla comparativa final**.

**Paso 0 — Lectura obligatoria de contexto y auditoría:**
Antes de escribir o modificar código, revisa estos archivos en este PC con Ubuntu y en la Raspberry Pi (tienes acceso por SSH):
1. `contexto_tarea2.md` (fuente de verdad actual del proyecto).
2. El enunciado oficial actualizado (`TIC3_Tarea2_6_modelos_corregido (1).docx`), en particular los requisitos **RF7, RF9, RF10, RF11 y RF12**.
3. El informe oficial de los 6 modelos (`resultados_pc_20261116_6modelos_01/entrega/INFORME_FINAL.md`), los scripts de preprocesamiento/entrenamiento de la Parte A y los artefactos guardados (SVM, Naive Bayes, Random Forest, CNN sobre GAF, LSTM y CNN+LSTM).
4. `inferencia/README.md`, el código actual del firmware del ESP32 (toolchain/framework que ya estamos usando), el servicio `tic3-imu.service` y la GUI PyQt6 en la Raspberry Pi, para integrar B2 **sin romper el funcionamiento verificado de la Parte B1**.

**Requisitos técnicos a implementar en la Parte B2:**

1. **Exportación a C y verificación de equivalencia (RF7):**
   - Implementa (o completa) el `script 05` para exportar los **6 modelos** junto con su preprocesamiento exacto (escaladores, extracción de características para ML, transformación GAF y escalado para DL) a C estándar usando aritmética `float32` (sin `double`) y dejando pesos/tablas en Flash (`const` o archivos binarios cargables) para respetar los límites de SRAM del ESP32 con WiFi/TCP activo.
   - Compila y ejecuta `prueba_pc` en este PC comparando las predicciones de C contra Python sobre ventanas reales del dataset, verificando equivalencia numérica y de clases en los 6 modelos.

2. **Inferencia real dentro del ESP32 (RF9):**
   - Mantén en el firmware del ESP32 la lectura del BMI270 a 200 Hz en unidades de `g` (misma orientación lumbar, eje Z hacia atrás) y agrega el modo de inferencia local con ventana circular de **400 muestras (2 s)** y avance de **200 muestras (1 predicción/s)**, aplicando exactamente el mismo preprocesamiento que en la Parte A.
   - En **modo ESP32**, el microcontrolador debe clasificar localmente y enviar por TCP **únicamente clase, confianza y tiempo de inferencia** (además del identificador del modelo activo y uso de memoria cuando corresponda para estado/métricas).
   - Conserva intacto el **modo Raspberry Pi** (envío continuo de `ax, ay, az` crudos a 200 Hz) para poder alternar dinámicamente entre ambos modos desde la GUI.

3. **Carga de un modelo a la vez desde la GUI (RF10):**
   - Implementa preferentemente la opción recomendada por el enunciado: **transferencia del modelo por socket TCP desde la GUI al ESP32 y almacenamiento en memoria Flash** (por ejemplo, partición SPIFFS/LittleFS/datos con un motor de inferencia C capaz de cargar y ejecutar los parámetros del modelo activo), asegurando que haya **un solo modelo cargado a la vez** y que el ESP32 confirme explícitamente a la GUI cuál quedó activo.
   - Si algún modelo DL requiere ajustes de resolución/arquitectura o un mecanismo alternativo para caber en SRAM/Flash del ESP32 dentro del margen de 1 s, documéntalo y propón la solución más robusta antes de compilar.

4. **Integración completa en la GUI PyQt6 y Raspberry Pi (RF11):**
   - Habilita en la GUI de la Raspberry Pi el selector funcional de destino (**Raspberry Pi** vs. **ESP32**), el selector para cargar cualquiera de los 6 modelos de a uno y el indicador claro del modelo activo en el destino seleccionado.
   - Muestra en vivo actividad predicha, confianza y tiempo de inferencia. En modo Raspberry Pi mantiene la gráfica de la señal en vivo; en modo ESP32 maneja limpiamente la gráfica indicando que el ESP32 solo transmite resultados de inferencia (RF9), manteniendo todo en hilos/procesos separados para no bloquear la interfaz.

5. **Validación de memoria/latencia y tabla comparativa final (RF12):**
   - Mide el tiempo de inferencia y el consumo de memoria (RAM y Flash) en el ESP32 para los 6 modelos.
   - Consolida la tabla comparativa oficial de los 6 modelos (F1 al azar, F1 por sujeto, tiempo de inferencia y memoria en Raspberry Pi y ESP32) y actualiza `contexto_tarea2.md` al finalizar.

**Forma de trabajo:**
Comienza leyendo `contexto_tarea2.md`, inspeccionando los 6 modelos locales, el firmware del ESP32 y el entorno de compilación/flasheo disponible (y verifica si el ESP32 está conectado por USB). Entrégame primero un diagnóstico breve de memoria estimada por modelo y el plan de arquitectura (especialmente cómo resolverás la carga por socket a Flash y el protocolo dual Modo Raspi / Modo ESP32) antes de aplicar cambios.
~~~~

**Resultado y uso:** Se realizó trabajo de exportación/validación C-Python,
motor, firmware, GUI y documentación B2 en iteraciones posteriores. No se
completó en esta conversación la tabla RF12 con mediciones físicas nuevas de los
seis modelos. Los cambios fueron integrados y ajustados; el despliegue y sus
límites se registran en `contexto_tarea2.md`.

## 2. Aprobación de arquitectura y autorización de flasheo/medición

**Etapa:** Parte B2 — requisitos de rendimiento, particiones y despliegue físico.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), ESP-IDF/esptool y terminal.

**Prompt literal:**

~~~~text
Apruebo el plan y la arquitectura propuesta (`esp_partition_mmap`, partición única de 384 KiB, carga `BEGIN -> CHUNK -> COMMIT -> ACTIVE` con SHA-256 y protocolo dual conservando B1).

**Ya tengo la ESP32 conectada por USB a este PC**, así que puedes ejecutar el flujo completo de B2 incluyendo detección de hardware, flasheo y mediciones reales.

Antes de compilar, verifica el puerto serie USB y el tamaño físico de la Flash con `esptool`, e incorpora estos 4 requisitos técnicos en el firmware ESP32:
1. Rendimiento CPU: sube el reloj de la ESP32 de 160 MHz a **240 MHz** y habilita optimización de compilación por rendimiento (`-O3` / `CONFIG_COMPILER_OPTIMIZATION_PERF`) para maximizar la probabilidad de que LSTM y CNN+LSTM cumplan con menos de 1 s sin reducir arquitectura.
2. Concurrencia y estabilidad: ejecuta la tarea de inferencia fijada en el **Core 1** (dejando WiFi/TCP en el Core 0) cuidando el Task Watchdog para que ninguna inferencia reinicie la placa ni corte TCP.
3. Gestión de RAM: utiliza un **buffer estático reutilizable (arena)** para los tensores intermedios de CNN-GAF y CNN+LSTM en lugar de asignaciones dinámicas repetidas al cambiar de modelo, evitando fragmentación de heap con WiFi/TCP activo.
4. Tabla de particiones: ajústala directamente al tamaño físico real de Flash que detectes por USB (4 MiB si aplica, o 2 MiB si ese es el chip físico).

Ejecuta el plan completo en este orden:
1. Adapta el script 05 (`float32`, sin reentrenar, usando los 6 artefactos oficiales) y genera los paquetes binarios de los 6 modelos.
2. Implementa el motor C y `prueba_pc`, compílalo y verifica equivalencia de características, GAF, salidas y clases contra Python sobre las 120 ventanas de test por sujeto.
3. Implementa, compila y **flashea el firmware B2 por USB en la ESP32** con ESP-IDF 6.1, comprobando que reconecte por WiFi/TCP sin errores.
4. Actualiza el servidor y la GUI PyQt6 en local y en la Raspberry Pi (manteniendo B1 funcional, agregando selector Raspberry/ESP32, carga de modelo con progreso y visualización limpia del estado/margen en SVM). Si necesitas que reinicie `tic3-imu.service` con `sudo` en la Raspberry antes de las pruebas en red, avísame en ese punto exacto.
5. Ejecuta la carga y medición real en la ESP32 con WiFi/TCP activo para los 6 modelos (latencia, RAM libre/mínima, mayor bloque disponible, memoria del motor y Flash), consolida la tabla comparativa oficial (RF12) y actualiza `contexto_tarea2.md`.
~~~~

**Resultado y uso:** La configuración B2 existente se inspeccionó; se detectó
por USB la ESP32-S3 con 16 MiB Flash, no 2/4 MiB. Se verificó que la tabla de
particiones ya presente en la placa coincide con la imagen B2. Más tarde se
flasheó solo la aplicación, con hash verificado. La nueva medición RF12 física
para los seis modelos no se realizó. Cambios previos de arquitectura/código se
reutilizaron y ajustaron; no se regeneraron ni reentrenaron los modelos por este
prompt.

## 3. Solicitud de pasos para medir en la ESP

**Etapa:** Parte B2 — operación y medición manual.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), instrucciones de uso.

**Prompt literal:**

~~~~text
Ahora probaré las medicione en la esp dame el paso a paso para hacerlo
~~~~

**Resultado y uso:** Se entregó una guía paso a paso para realizar mediciones.
No generó código.

## 4. Reiteración de pasos para medir en la ESP

**Etapa:** Parte B2 — operación y medición manual.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), instrucciones de uso.

**Prompt literal:**

~~~~text
Ahora probaré hacer las mediciones en la esp dame el paso a paso para hacerlo
~~~~

**Resultado y uso:** Se volvió a proporcionar la guía de medición. No generó
código ni produjo mediciones por sí mismo.

## 5. Reporte de gráfica ausente

**Etapa:** Parte B2 — visualización en GUI Raspberry Pi.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), diagnóstico de firmware,
servidor y GUI.

**Prompt literal:**

~~~~text
La ESP no me da el gráfico en tiempo real. No me grafica nada
~~~~

**Resultado y uso:** El reporte motivó el ajuste posterior de transmisión y
visualización. No se puede atribuir un cambio de código aislado a este mensaje;
la implementación se concretó con el prompt siguiente.

## 6. Solicitud de enviar aceleraciones para graficar

**Etapa:** Parte B2 — telemetría ESP32 y gráfica en tiempo real de la Raspberry.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), C/C++ firmware y Python/
PyQt6.

**Prompt literal:**

~~~~text
Haz que la esp envíe las aceleraciones para que la raspi grafique en tiempo real
~~~~

**Resultado y uso:** Se ajustó el firmware/protocolo para incluir una
previsualización acotada de aceleraciones en modo ESP32 y se actualizó la GUI.
Se documentaron pruebas de regresión y se flasheó una versión con la gráfica.
El código se usó después de ajustes, no sin revisión.

## 7. Reporte de Quieto no detectado

**Etapa:** Parte B2 — clasificación local en ESP32.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), análisis de métricas,
preprocesamiento y modelos.

**Prompt literal:**

~~~~text
Funciona, el único problema es que el estado "Quieto" no lo detecta bien cuando se hace la inferencia en la esp
~~~~

**Resultado y uso:** Se auditó el comportamiento de los seis modelos y el
conjunto de prueba. Se implementó en C y en la referencia de Python una regla
común de detección de reposo basada en magnitud y variabilidad de 400 muestras;
los pesos originales no se reentrenaron. La verificación offline reportó
30/30 ventanas Quieto detectadas y 0 falsos positivos de actividad en las
ventanas oficiales. Se usó el código tras ajustes. La validación física nueva
quedó pendiente.

## 8. Reporte de Naive Bayes y cortes en modelos recurrentes

**Etapa:** Parte B2 — detección Quieto y continuidad temporal LSTM/CNN+LSTM.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), C/C++ firmware, métricas de
modelo y GUI.

**Prompt literal:**

~~~~text
A la hora de hacer la infeerencia con los modelos de la esp pasa lo siguiente:
En naiv bayes, no se detecta el estado de quieto.
En LSTM y CNN+LSTM no se detecta el estado de quieto y la inferencia se "corta" entre medio. Es decir que dice, esperando 400 muestras infiere y luego vuelve a decir esperando muestras, en los otros en cambio no pasa eso, si no que siguen clasificando más a tiempo real. Estos modelos toman el estado de quieto como caminar
~~~~

**Resultado y uso:** Además del detector Quieto común, se ajustó el planificador
para encolar la ventana más reciente al terminar una inferencia si ya llegaron
200 muestras nuevas, y la GUI para distinguir inferencia ocupada de espera por
ventana. El ajuste fue incorporado en código. La rapidez física no se dio por
validada; la sesión previa al último flasheo informó una inferencia LSTM de
4.69 s y ventanas perdidas.

## 9. Solicitud de corregir los modelos y quitar la pausa

**Etapa:** Parte B2 — corrección de clasificación y continuidad de inferencia.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), motor C, firmware y GUI.

**Prompt literal:**

~~~~text
Entonces, corrige los comportamientos de clasificación de todos los modelos en los que sea necesario. Haz que en los modelos LSTM y CNN+LSTM no haga esa pausa
~~~~

**Resultado y uso:** Se aplicó el detector Quieto compartido y la política de
encolar la ventana más reciente al terminar. Se conservaron los pesos/modelos
oficiales. Esto reduce el tiempo muerto por planificación, pero no puede hacer
que un modelo procese a 1 Hz si su cálculo tarda más de un segundo. El código se
usó con ajustes; faltaba comprobarlo físicamente tras despliegue.

## 10. Reporte de deterioro general de clasificación

**Etapa:** Parte B2 — diagnóstico de errores entre actividades.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), diagnóstico de estado,
artefactos y rendimiento.

**Prompt literal:**

~~~~text
Los modelos siguen sin detectar el estado quieto. Además ahora clasifican peor, clasifican quieto como caminar , saltar como trotar, etc. ¿Hay alguna forma de arreglar esto? Antes de que hicieras los cambios funcionaba incluso mejor
~~~~

**Resultado y uso:** Se aclaró que el firmware actualizado aún no estaba
instalado en el dispositivo en ese momento y que el detector Quieto solo puede
convertir ciertas ventanas en Quieto; no puede cambiar por sí mismo una clase
activa como Saltar a Trotar. Se observó evidencia de inferencia LSTM lenta en la
sesión previa (4.69 s, 49 ventanas perdidas). No se reentrenaron modelos ni se
presentó una corrección general de las confusiones como resuelta. El diagnóstico
quedó pendiente de validación con ventanas nuevas y servicio actualizado.

## 11. Aclaración de conexión USB

**Etapa:** Parte B2 — detección de hardware para flasheo.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), diagnóstico local; después
se usó `esptool`.

**Prompt literal:**

~~~~text
La esp está conectada al usb en este mismo pc
~~~~

**Resultado y uso:** Se comprobó que el sandbox inicial no mostraba el
dispositivo. La aclaración permitió identificar `/dev/ttyACM0` con permisos de
dispositivo y consultar el chip y la Flash. No generó código.

## 12. Resultado de `ls` en Ubuntu

**Etapa:** Parte B2 — identificación del puerto serie.

**Herramienta/modelo:** Salida de terminal Ubuntu compartida con OpenAI Codex
(familia GPT-6); `esptool` se ejecutó después desde el entorno de trabajo.

**Prompt literal:**

~~~~text
diego@lenovo:~$ ls /dev/ttyUSB* /dev/ttyACM*
ls: cannot access '/dev/ttyUSB*': No such file or directory
/dev/ttyACM0
~~~~

**Resultado y uso:** Se confirmó el puerto USB serie `/dev/ttyACM0`. `esptool`
detectó ESP32-S3 y Flash física de 16 MiB. No generó código.

## 13. Autorización de flasheo

**Etapa:** Parte B2 — instalación del firmware en hardware real.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), esptool 5.4.0 y firmware
compilado con ESP-IDF 6.1.

**Prompt literal:**

~~~~text
Hazlo
~~~~

**Resultado y uso:** Se comparó la tabla de particiones de la placa con la
imagen, se verificó que coincidían y se escribió solo la aplicación en
`0x10000`. `esptool` verificó el hash del binario escrito y reinició la ESP.
Después, la API de la Raspberry reportó ESP en línea y CPU a 240 MHz, pero sin
ventana válida ni inferencia nueva. El backend requería reinicio con `sudo`; no
se introdujo contraseña. Se usó el binario compilado tal cual.

## 14. Solicitud de actualizar el contexto del proyecto

**Etapa:** Documentación de Parte B2.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), edición de Markdown.

**Prompt literal:**

~~~~text
Actualiza el contexto_tarea2.md en base a lo que hiciste
~~~~

**Resultado y uso:** Se añadió a `contexto_tarea2.md` el estado de hardware,
Flash/particiones, escritura verificada, estado de la API y reinicio pendiente
del backend. Documento actualizado por la IA.

## 15. Solicitud de consolidar los prompts

**Etapa:** Registro de uso de IA y documentación de la tarea.

**Herramienta/modelo:** OpenAI Codex (familia GPT-6), creación de este archivo
Markdown.

**Prompt literal:**

~~~~text
Necesito que me des un Archivo.md, que consolide todos los prompts usados por el
grupo durante el desarrollo de la tarea (Esta conversación). Para
cada prompt debe indicarse:
o Etapa o actividad a la que corresponde (ej. "Parte A entrenamiento, parte B1 inferencia en la raspi o parte B2 inferencia en la esp").
o El prompt tal como fue escrito (texto completo, sin editar a posteriori).
o Herramienta/modelo de IA utilizado.
o Una breve nota de qué resultado dio y si el código generado se usó tal cual, se ajustó, o
se descartó.
~~~~

**Resultado y uso:** Este documento consolida los prompts visibles en la
conversación. El archivo fue creado por la IA. No se afirma que incluya mensajes
de otros chats o prompts que no estén presentes en este historial.
