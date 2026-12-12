# Comparación de seis modelos

Resultados de prueba con partición por sujeto y partición aleatoria por captura, más mediciones de Raspberry Pi desde `inferencia/evidencias/rf12_sujeto/benchmark.csv`. F1 se expresa como macro-F1. Para ESP32 se conserva una serie física breve de Naive Bayes y la latencia LSTM ya informada en la PPT previa; esta última no tiene log bruto adjunto. Se distingue el tamaño del paquete Flash de la arena estática y de la RAM total.

| Modelo | F1 macro prueba (sujeto) | F1 macro prueba (azar por captura) | Raspberry Pi mediana (ms/ventana) | Raspberry Pi RSS cargado (MB) | ESP32 paquete .bin (KiB) | Arena B2 compartida (KiB) | ESP32 latencia (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Naive Bayes | 0.703 | 0.773 | 4.187 | 149.2 | 2.7 | 92 | 278.9–280.2 |
| Random Forest | 0.845 | 0.783 | 15.472 | 166.6 | 63.5 | 92 | N/D |
| SVM RBF | 0.778 | 0.688 | 4.411 | 158.3 | 11.0 | 92 | N/D |
| CNN | 0.661 | 0.696 | 2.397 | 637.1 | 112.4 | 92 | N/D |
| LSTM | 0.081 | 0.329 | 30.053 | 641.0 | 122.3 | 92 | ~4,690† |
| CNN+LSTM | 0.703 | 0.812 | 33.132 | 646.8 | 257.3 | 92 | N/D |

Los tamaños `.bin` se calcularon desde `manifest.json` y corresponden al paquete serializado, no al uso de RAM. La arena de 94 208 bytes (92 KiB) es un buffer estático reutilizado por el motor; no equivale a RAM total o heap libre por modelo. La latencia de Naive Bayes es el rango observado en `inferencia/evidencias/b2/grafica_esp32.json` con BMI270; es una muestra breve sin actividad etiquetada. † LSTM (~4,69 s; 49 ventanas fuera de 1 Hz) se conserva de la PPT anterior, sin log bruto adjunto. N/D significa que no hay medición disponible.

## Interpretación y alcance

- Los dos F1 se calculan con esquemas de partición diferentes; no son mediciones intercambiables. La partición por sujeto es la referencia para generalización entre personas.
- `loaded_mb` es RSS residente reportado en la evidencia Raspberry Pi.
- `prueba_pc` reporta 720/720 clases iguales y tolerancias numéricas aprobadas. La evidencia disponible no constituye un benchmark físico completo de los seis modelos ni una medición de RAM total en ESP32.
- El modelo final CNN+LSTM aparece como `Stacking` en algunos nombres de artefactos.
