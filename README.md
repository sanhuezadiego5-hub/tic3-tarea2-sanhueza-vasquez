# TIC3 — Tarea 2: Reconocimiento de actividad física

Repositorio consolidado para la Parte A (entrenamiento) y las partes B1/B2 (inferencia en Raspberry Pi y ESP32). El nombre de entrega es `tic3-tarea2-sanhueza-vasquez`.

## Contenido

- `sensores/datos_originales/`: CSV originales y metadatos de Diegosan, Vichovas, S01 y S02. No se recortaron las señales; las capturas de correr incluyen el recorrido de ida y vuelta. Se confirmó la orientación lumbar común, con Z hacia atrás.
- `entrenamiento/codigo/`: preparación, entrenamiento, comparación, auditoría y exportación a ESP32.
- `entrenamiento/datos_preparados/`: ventanas, configuración, preparación y manifiesto empleados por los experimentos.
- `entrenamiento/modelos/`: artefactos completos de los seis modelos para partición por sujeto y por captura.
- `entrenamiento/resultados/`: informe, métricas y tabla comparativa.
- `inferencia/raspi/`: GUI, servidor, recepción/protocolo TCP, almacenamiento CSV, procesamiento e inferencia B1/B2, pruebas y paquete B1 listo para cargar.
- `inferencia/esp32/sample_project/`: firmware ESP-IDF: BMI270, adquisición, buffer, transmisión TCP/Wi-Fi, recepción de comandos e inferencia B2, junto con pruebas.
- `inferencia/esp32/b2/`: motor C, verificadores, benchmark, manifiesto y paquetes de los seis modelos para la ESP32.
- `inferencia/evidencias/`: resultados medidos y verificaciones disponibles.
- `prompts.md`: los registros completos adjuntos de Parte A, B1 y B2, incluidos sus prompts literales y notas de resultado/uso.
- `nota1/`: digest IEEE editable y PDF (dos páginas).
- `nota2/`: presentación oficial en PDF adjuntada por el grupo y archivo PPTX editable disponible.
- `enunciado/`: instructivo aplicado.
- `PENDIENTES_DE_ENTREGA.md`: alcance y limitaciones de las mediciones disponibles; no sustituye datos ausentes.

## Raspberry Pi

El paquete de inferencia B1 está en `inferencia/raspi/modelos/completo_sujeto/`; incluye los seis modelos, parámetros de preprocesamiento, manifiesto con hashes y vectores de validación. El servidor usa ese paquete por defecto. Instala Python 3 y los paquetes de `inferencia/raspi/requirements-raspi.txt`; para abrir la GUI Qt se requiere un entorno gráfico y PyQt6. Ejecuta `python3 inferencia/raspi/imu_server.py` desde la raíz del repositorio. Por defecto, datos/sesiones quedan en `sensores/` y el servidor ofrece los puertos TCP 5001 (muestras), TCP 5000 (control) y HTTP 8080 (GUI web). Configura IP y red en la interfaz/firmware para el entorno de evaluación.

Para verificar las pruebas del receptor y protocolo, primero genera los fixtures nativos (requiere un compilador C):

```bash
cd inferencia/esp32/sample_project
gcc -std=c11 -I main main/imu_stream.c main/imu_wire.c tests/wire_fixture.c -o /tmp/tic3_wire_fixture
/tmp/tic3_wire_fixture /tmp/tic3-wire.bin /tmp/tic3-json.bin
cd ../../..
TIC3_WIRE_FIXTURE=/tmp/tic3-wire.bin TIC3_JSON_FIXTURE=/tmp/tic3-json.bin python3 -m unittest discover -s inferencia/raspi -p 'test_*.py' -v
```

La GUI Qt independiente se inicia con `python3 inferencia/raspi/imu_gui_qt.py`; normalmente se controla desde el navegador web del servidor.

## ESP32

Requiere ESP-IDF 6.1 y una placa compatible con el firmware. Entra a `inferencia/esp32/sample_project/`, activa ESP-IDF 6.1 y copia `sdkconfig.defaults.example` a `sdkconfig.defaults`; edita localmente SSID, dirección de Raspberry y otros ajustes. `sdkconfig` y `sdkconfig.defaults` están excluidos de Git para no publicar configuración local. Compilación limpia de B1:

```bash
./build_b1.sh
```

Para habilitar el motor B2 en la compilación, configura las variables CMake `TIC3_B1_STREAM=ON` y `TIC3_B2=ON` y compila en una carpeta separada:

```bash
./build_b2.sh
```

Los modelos B2 se distribuyen como paquetes en `inferencia/esp32/b2/paquetes/`; usa el flujo de carga documentado en `inferencia/esp32/b2/README.md`.

## Reproducir preparación, entrenamiento y exportación

Desde la raíz del repositorio, con las dependencias Python instaladas en el entorno correspondiente:

```bash
python3 entrenamiento/codigo/entrenamiento_pc/auditar.py --root sensores/datos_originales --out /tmp/tic3-audit
python3 entrenamiento/codigo/entrenamiento_pc/preparar.py --config entrenamiento/codigo/entrenamiento_pc/config_final_6modelos.json --audit /tmp/tic3-audit/auditoria.json --out /tmp/tic3-preparado
python3 entrenamiento/codigo/entrenamiento_pc/entrenar.py --prepared /tmp/tic3-preparado --out /tmp/tic3-entrenamiento --protocol sujeto --smoke
```

El comando `--smoke` comprueba el flujo de entrenamiento con una ejecución corta; omítelo para el entrenamiento completo. Para regenerar el paquete B1 de Raspberry Pi usa `python3 entrenamiento/codigo/preparar_paquete.py --source entrenamiento/modelos/completo_sujeto --out /ruta/nueva/no_existente`. Para reexportar los modelos a C/ESP32 usa `python3 entrenamiento/codigo/ML_TIC3/2_esp32/entrenamiento/05_entrenar_esp32.py --source entrenamiento/modelos/completo_sujeto --out inferencia/esp32/b2/paquetes`.

## Por qué no se incluyen las carpetas `build-*`

`build-b1/` y `build-b2/` son directorios generados por ESP-IDF: contienen objetos, cachés CMake, rutas del equipo, ELF y firmware compilado dependiente de la placa/configuración. No son fuentes ni hacen reproducible el build. Se excluyen de Git para evitar binarios grandes y archivos obsoletos; el proyecto incluye fuentes, CMake, particiones, configuración de ejemplo y comandos para regenerarlos. Los binarios de modelos ESP32 sí están incluidos porque son artefactos de despliegue requeridos.

## Comparación y limitaciones documentadas

La comparación de seis modelos, incluidos F1 por protocolo y recursos Raspberry Pi/ESP32 disponibles, está en `entrenamiento/resultados/comparacion_6_modelos.md`. La evidencia C/Python informa 720/720 clases iguales (120 por modelo). En ESP32 se conserva una serie física breve de Naive Bayes y la latencia LSTM reportada en la PPT anterior; esta última no tiene log bruto adjunto. La arena estática común es 92 KiB; la RAM total por modelo no está medida. La demostración presencial ya fue realizada.
