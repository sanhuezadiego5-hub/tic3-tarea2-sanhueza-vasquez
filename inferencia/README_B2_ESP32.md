# Parte B2 — exportación e inferencia C en ESP32-S3

Estado: exportación y equivalencia PC verificadas; firmware flasheado; despliegue Raspberry preparado. La evidencia física disponible registra latencia de inferencia Naive Bayes con BMI270 de 278,932–280,215 ms. No hay medición de RAM ni mediciones para los otros cinco modelos.

## Artefactos y contrato

`05_entrenar_esp32.py` carga exclusivamente los seis artefactos oficiales por sujeto; no entrena. `paquetes/manifest.json` identifica pesos de origen y SHA-256 de los paquetes. El paquete contiene cabecera de 1024 bytes, directorio de 64 slots y arreglos little-endian float32/int32. No es un volcado de estructuras dependiente del compilador. CNN conserva BatchNormalization independiente. LSTM conserva ambas capas (64 y 32 unidades); CNN+LSTM conserva los extractores y la fusión originales. No se modifican arquitecturas, pesos, resolución GAF ni clases.

RF: StandardScaler original trabaja en float64 y el bosque compara entradas convertidas a float32 contra umbrales float64. Exportar ambos ingenuamente a float32 altera decisiones cercanas a frecuencias discretas. Las fronteras del bosque se convierten a coordenadas originales de características y se redondean hacia abajo para la comparación `<=`; los parámetros del scaler también se conservan. Esta transformación se valida por salidas, además de clases. No equivale a reentrenar ni podar el bosque.

El motor `b2_engine.c` es C99 compartido entre `prueba_pc` y ESP-IDF. Toda aritmética de inferencia es float32; compilación con errores ante promociones a double, sin fast-math y sin contracción FMA. Python original puede usar float64 en scaler/FFT/correlación: equivalencia significa tolerancias explícitas y clases iguales, no identidad binaria.

Entrada: 400×3 en g, 200 Hz, ax/ay/az y gravedad conservadas. PAA GAF: 16 segmentos de 13 y 16 de 12 muestras; 32×32×3, límites de train, clipping y arccos/cos. ML: 35 características, energía unilateral rFFT sin duplicar bins, orden original. Desviación poblacional, correlación de Pearson y tratamiento de señal constante. LSTM: media/std guardadas. Antes del clasificador se aplica un detector de reposo común a los seis modelos: media de |XYZ| entre 0,80 y 1,20 g y desviación temporal de |XYZ| ≤0,04 g. Es independiente de la orientación y conserva los pesos oficiales; el motor C y la referencia Python aplican la misma regla. El umbral deja margen frente a train (Quieto máximo 0,0153 g; actividad dinámica mínima 0,0880 g). En las 120 ventanas de test marcó las 30 Quieto y ninguna actividad como reposo. Ventaneo de inferencia 400/200; entrenamiento permanece 400/400.

## Firmware y memoria

Hardware detectado con esptool: ESP32-S3 rev 0.2, identificador de hardware omitido, Flash física 16 MiB y PSRAM integrada 8 MiB. PSRAM no habilitada. Configuración B2: CPU 240 MHz, CONFIG_COMPILER_OPTIMIZATION_PERF y motor -O3. Tabla `partitions-b2.csv`: NVS/PHY en offsets previos, app 1.5 MiB, partición `model` única 384 KiB, resto reservado.

Pesos leídos desde Flash por esp_partition_mmap; no se copian completos a SRAM. Arena estática reutilizable de 94.208 bytes para GAF/convoluciones/características, más anillo y copia 400×3. LSTM se ejecuta por instante con estados de ambas capas; no almacena la secuencia intermedia 400×64. Cambiar modelo no reserva tensores en heap.

Adquisición FIFO BMI270 a 200 Hz, ±8 g y sin giroscopio en Core 1, prioridad 8. Inferencia Core 1, prioridad 3; WiFi/TCP Core 0. Se cede un tick periódicamente entre grupos de filas/bins/instantes; Task WDT permanece habilitado (5 s, idle en ambos cores). La latencia medida incluye esas cesiones y preprocesamiento, excluye adquisición/red.

Compilar con ESP-IDF 6.1, configuración privada `build-b2/sdkconfig.b2`, `-D TIC3_B1_STREAM=ON -D TIC3_B2=ON`. La opción B2 es independiente de B1; sin B2 se conservan las rutas previas. No publicar sdkconfig ni imágenes con credenciales.

## Transporte y transacciones

Se conservan TCP datos 5001 y control 5000, framing uint32 big-endian, cabecera TIC3 de 96 bytes y CRC32 existente, máximo 1200 bytes. Tipos nuevos: 20=estado/resultados B2 y 21=comando B2. HELLO/CONFIG/START/STOP y ACK existentes conservan formato. Solo un hilo posee cada socket.

Payload B2: JSON plano. Cada comando tiene secuencia única confirmada en `ack`; repetir la secuencia es idempotente. BEGIN invalida el modelo anterior y borra solo su partición. CHUNK lleva offset consecutivo y hasta 384 bytes en hexadecimal. COMMIT comprueba tamaño, SHA-256 y estructura del motor; solo después escribe un marcador persistente y comunica ID activo. Si falla o se interrumpe la carga, no hay modelo activo; se inicia una nueva carga. Arranque valida hash y estructura antes de restaurar. No existe un segundo slot de modelo.

Cambiar destino/modelo requiere parada confirmada y espera a que termine la inferencia. Se invalidan ventana y resultados. Modo Raspberry conserva bloques de 200 muestras y proceso Python B1; modo ESP32 alimenta anillo local y suprime DATA y previsualización XYZ. Transmite clase, confianza/margen, ms, modelo y estado/memoria. SVM mantiene confidence=null en API, sin probabilidad inventada; value representa el margen OVR de la clase votada. Cuando actúa el detector común de reposo, la API marca `quiet_gate=true` y no presenta la regla como probabilidad calibrada. Durante replay técnico se añade vector de salidas para auditar equivalencia; este vector no se envía en adquisición BMI270.

El worker fija su siguiente ventana al conteo actual cuando termina una inferencia, si ya llegaron 200 muestras nuevas. Esto evita que una inferencia que cruce un límite de stride espere otro segundo para volver a empezar; las ventanas intermedias se descartan y aumenta `missed_windows`. La GUI conserva visible la última clase mientras el ESP informa `busy`, distingue calentamiento de 400 muestras de inferencia en curso y solo declara obsoleto el resultado si deja de llegar el heartbeat o el worker está inactivo.

El receptor usa colas de comandos y procesa transferencias en el hilo TCP; PyQt6 conserva QThread HTTP. La GUI solo muestra modelo/destino confirmados, progreso y errores. En ESP32 muestra un aviso en lugar de señal. Reconexión/reinicio durante transferencia cancela su cola para exigir una recarga completa.

## Verificación

`evidencias/b2/prueba_pc.json`: 120 ventanas reales por modelo, seis series de clases idénticas. Tolerancias: error escalado de características <1e-3, absoluto GAF <1e-5, salidas <1e-3; clases exactas. Resultados actuales mucho menores. `verificar_pc.py` ejecuta prueba_pc como proceso, no una reimplementación Python del motor.

`medir_esp32.py` carga los seis paquetes por la API que usa la GUI; envía ventanas de test identificadas como replay, ejecuta el motor en la placa con WiFi/TCP activo, verifica clases y salidas, y mide 20 repeticiones tras calentamiento. Es inferencia real en hardware de señales de dataset, no una evaluación de actividades físicas en vivo. El endpoint técnico /api/b2/test requiere parada y una ventana float32 finita; no escribe dataset.

RAM libre/mínima/mayor bloque: SRAM interna con capacidad de 8 bits, WiFi activo. Mínima es acumulada desde arranque; no atribuirla como pico aislado de cada modelo. Arena es reserva estática compartida, incluso al usar ML. Flash modelo es tamaño binario completo; Flash firmware se reporta por separado. Las métricas RSS Raspberry incluyen Python/bibliotecas y no son bytes de pesos.


## Cambio solicitado: gráfica mientras ESP32 infiere

El 2 de diciembre el usuario pidió enviar también aceleración en modo ESP32.
Esta versión se aparta de RF9 estricto (solo resultados) y mantiene inferencia
local. Telemetría agrega preview hexadecimal de hasta 20 XYZ int16 big-endian,
preview_first (secuencia) y preview_gen (generación). El receptor convierte a g
con raw/4096, conserva 400 puntos y limpia la traza ante saltos/reinicios. GUI
refresca cada 200 ms. La captura e inferencia siguen a 200 Hz; la previsualización
es acotada y puede perder muestras si el canal se bloquea más de 100 ms, sin
alterar la inferencia local. No es un canal nuevo de guardado de dataset.

Firmware y servicio actualizados y prueba técnica BMI270 aprobada: 400 puntos,
inferencia NB ~279–280 ms, sin evaluar actividad etiquetada. Evidencia:
../evidencias/b2/grafica_esp32.json. Ya no aplica a esta versión la descripción
anterior de gráfica deshabilitada/supresión total de XYZ en modo ESP32.
