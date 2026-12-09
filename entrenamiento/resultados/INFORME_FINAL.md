# Evaluación de 6 modelos entrenados en PC

Ámbito: 32 capturas, 217,284 muestras originales elegibles, 540 ventanas de 400×3 en g a 200 Hz nominales. Sujetos: Diegosan, Vichovas, sensores:S01, sensores:S02. Recorte cero y paso 400, sin solapamiento. Sin filtrado, rotación, eliminación de gravedad, interpolación ni relleno. Se conservan giros durante Correr sin marcas temporales.

S01/S02 se incorporan tras confirmación del usuario de orientación consistente. Sus ejes en m/s² se dividen por 9.80665; se conservan t_s y seq para verificar continuidad. Los originales no se modifican. La tasa efectiva de sensores ronda 202 Hz frente a 200 Hz nominales; se conserva el contrato de 400 muestras sin remuestrear.

## Cobertura del dataset

| Sujeto | Caminar | Trotar | Correr | Saltar | Quieto | Total |
|---|---:|---:|---:|---:|---:|---:|
| Diegosan | 30 | 30 | 20 | 20 | 20 | 120 |
| Vichovas | 30 | 20 | 20 | 20 | 30 | 120 |
| sensores:S01 | 30 | 30 | 30 | 30 | 0 | 120 |
| sensores:S02 | 60 | 60 | 0 | 60 | 0 | 180 |

## Comparación en prueba

| Modelo | F1 azar por captura | F1 por sujeto | Accuracy por sujeto | Balanced accuracy por sujeto | Entrenamiento s | Latencia ms/ventana PC | Archivo bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Naive_Bayes | 0.7734 | 0.7026 | 0.7917 | 0.7667 | 0.0981 | 6.0907 | 5545 |
| Random_Forest | 0.7835 | 0.8450 | 0.8833 | 0.8600 | 0.7015 | 28.4634 | 228618 |
| SVM_RBF | 0.6877 | 0.7785 | 0.8250 | 0.7933 | 0.0152 | 2.8399 | 25745 |
| CNN | 0.6962 | 0.6611 | 0.6917 | 0.7300 | 18.6608 | 2.3568 | 417551 |
| LSTM | 0.3291 | 0.0805 | 0.1750 | 0.2067 | 98.7800 | 27.2195 | 415308 |
| CNN+LSTM | 0.8117 | 0.7032 | 0.7250 | 0.7700 | 27.4973 | 27.8136 | 419295 |

La tabla metricas_por_actividad.csv reúne precision, recall, F1 y soporte de las cinco actividades para los modelos seleccionados y ambos protocolos. Todas las métricas por actividad y matrices con orden Caminar/Trotar/Correr/Saltar/Quieto están en las carpetas de cada protocolo. F1 macro incluye las cinco clases. Latencia serial incluye características o GAF/normalización y predicción, mediana de 10 repeticiones tras calentamiento; mide este PC, no hardware de despliegue. Tamaño de archivo no equivale a RAM. Tiempo de stacking en tabla es incremental: requiere entrenar antes CNN y LSTM.

## Protocolo sujeto

Modelo seleccionado por F1 macro de validación: Naive_Bayes (0.6556). Empates en el máximo: Naive_Bayes. Desempate estable por orden predefinido de modelos, sin usar test.

train: 300 ventanas; sujetos: Diegosan, sensores:S02; clases ausentes: ninguna.

val: 120 ventanas; sujetos: sensores:S01; clases ausentes: Quieto.
Advertencia: F1 macro conserva las cinco clases; las ausentes reciben F1=0. Validación no permite medir ni seleccionar rendimiento en esas clases, y su máximo F1 macro se reduce. Balanced accuracy solo promedia las clases presentes.

test: 120 ventanas; sujetos: Vichovas; clases ausentes: ninguna.

Ventanas por actividad y partición:

| Actividad | Train | Validación | Prueba |
|---|---:|---:|---:|
| Caminar | 90 | 30 | 30 |
| Trotar | 90 | 30 | 20 |
| Correr | 20 | 30 | 20 |
| Saltar | 80 | 30 | 20 |
| Quieto | 20 | 0 | 30 |

- Naive_Bayes: F1 train=0.995, val=0.656, test=0.703; menor F1 por clase: Trotar=0.000; mayor confusión: Trotar → Correr: 17 ventanas.
- Random_Forest: F1 train=1.000, val=0.630, test=0.845; menor F1 por clase: Trotar=0.519; mayor confusión: Trotar → Correr: 13 ventanas.
- SVM_RBF: F1 train=0.998, val=0.618, test=0.778; menor F1 por clase: Trotar=0.519; mayor confusión: Trotar → Correr: 11 ventanas.
- CNN: F1 train=0.798, val=0.578, test=0.661; menor F1 por clase: Quieto=0.000; mayor confusión: Quieto → Caminar: 30 ventanas; 20 épocas DL.
- LSTM: F1 train=0.507, val=0.506, test=0.081; menor F1 por clase: Correr=0.000; mayor confusión: Quieto → Caminar: 30 ventanas; 15 épocas DL.
- CNN+LSTM: F1 train=0.778, val=0.528, test=0.703; menor F1 por clase: Quieto=0.000; mayor confusión: Quieto → Caminar: 30 ventanas; 8 épocas DL.

## Protocolo azar_captura

Modelo seleccionado por F1 macro de validación: Random_Forest (0.9713). Empates en el máximo: Random_Forest. Desempate estable por orden predefinido de modelos, sin usar test.

train: 360 ventanas; sujetos: Diegosan, Vichovas, sensores:S01, sensores:S02; clases ausentes: ninguna.

val: 90 ventanas; sujetos: Diegosan, Vichovas, sensores:S01; clases ausentes: ninguna.

test: 90 ventanas; sujetos: Diegosan, Vichovas, sensores:S01; clases ausentes: ninguna.

Ventanas por actividad y partición:

| Actividad | Train | Validación | Prueba |
|---|---:|---:|---:|
| Caminar | 90 | 40 | 20 |
| Trotar | 100 | 20 | 20 |
| Correr | 50 | 10 | 10 |
| Saltar | 90 | 10 | 30 |
| Quieto | 30 | 10 | 10 |

- Naive_Bayes: F1 train=0.984, val=0.854, test=0.773; menor F1 por clase: Trotar=0.596; mayor confusión: Saltar → Trotar: 13 ventanas.
- Random_Forest: F1 train=1.000, val=0.971, test=0.783; menor F1 por clase: Saltar=0.462; mayor confusión: Saltar → Trotar: 21 ventanas.
- SVM_RBF: F1 train=0.998, val=0.843, test=0.688; menor F1 por clase: Saltar=0.000; mayor confusión: Saltar → Trotar: 30 ventanas.
- CNN: F1 train=0.897, val=0.715, test=0.696; menor F1 por clase: Saltar=0.636; mayor confusión: Saltar → Trotar: 16 ventanas; 14 épocas DL.
- LSTM: F1 train=0.576, val=0.413, test=0.329; menor F1 por clase: Quieto=0.000; mayor confusión: Trotar → Correr: 17 ventanas; 13 épocas DL.
- CNN+LSTM: F1 train=0.930, val=0.792, test=0.812; menor F1 por clase: Saltar=0.605; mayor confusión: Saltar → Trotar: 15 ventanas; 11 épocas DL.

## Interpretación y limitaciones

Los protocolos difieren en sujetos y tamaño de entrenamiento (300 frente a 360 ventanas). La diferencia de resultados no aísla el efecto de cambiar de persona. Por sujeto se aplica: train/val/test por sujeto. Es una sola partición; no equivale a validar todas las combinaciones de personas. Los resultados previos de prueba con Vichovas ya se observaron en una ejecución anterior; este holdout se mantiene fijo y no se ajustaron hiperparámetros ni épocas a partir de sus resultados.
Las clases no tienen la misma cobertura por persona: solo Diegosan y Vichovas aportan Quieto. Con cuatro sujetos no es posible tener Quieto en tres particiones disjuntas por sujeto; se preserva la independencia y se documentan las clases ausentes en validación. Los valores altos al azar pueden aprovechar que las mismas personas aparecen en varias particiones, aun conservando capturas completas.
Las capturas de 60 o 120 s aportan aproximadamente tres o seis veces más ventanas que una de 20 s: las métricas por ventana dan mayor peso a los archivos largos. No se cambian ponderaciones de los clasificadores originales. Las ventanas de una captura están correlacionadas. F1 macro y balanced accuracy ayudan a describir desbalances, pero no sustituyen el soporte de cada clase. Las confusiones anteriores son observadas; atribuirlas a giros, estilo o montaje requeriría más evidencia.
Ninguna persona/actividad cumple los 180 segundos exigidos. Entrenamiento completo significa ejecución con todos los registros elegibles disponibles, sin certificar el mínimo de adquisición.
Se conservan las características y arquitecturas de los tres ML seleccionados y GAF/CNN, LSTM y fusión de embeddings congelados. Adam 1e-3, máximo 30 épocas, paciencia 6 por val_loss con mejores pesos restaurados; lote 16, semilla 42. Escaladores, normalización y límites GAF solo aprenden de train. Test no selecciona épocas ni hiperparámetros.
Las pruebas breves previas se guardan separadas. No se entrenó regresión ni se exportó C/TFLite ni se desplegó inferencia.

## Reproducción

Ver Tarea_2/entrenamiento_pc/README_6modelos.md y config_final_6modelos.json para la selección vigente; la configuración del entrenamiento de origen se conserva en ejecucion_origen.json. Configuración exacta, código, dependencias y particiones se conservan en cada ejecución. Los modelos seleccionados de ambos protocolos pasaron verificación de recarga.

## Procedencia de los modelos

Esta entrega selecciona seis modelos entrenados el 12 de noviembre de 2026, conservando pesos, transformadores, particiones y métricas. No se ejecutó un entrenamiento nuevo el 16 de noviembre: el cambio del enunciado elimina KNN y Árbol de Decisión sin cambiar las arquitecturas de los seis restantes. CNN+LSTM es la fusión de embeddings congelados denominada Stacking en el código original, no una red secuencial nueva. Ver SELECCION.json para hashes y origen.
