# Comparación de seis modelos

Resultados de prueba con partición por sujeto y partición aleatoria por captura, más mediciones de inferencia en Raspberry Pi desde `rf12_sujeto/benchmark.csv`. F1 se expresa como macro-F1. La evidencia ESP32 incluye una medición física de latencia para Naive Bayes con sensor BMI270; no incluye RAM ni latencias para los otros modelos.

| Modelo | F1 macro prueba (sujeto) | F1 macro prueba (azar por captura) | Raspberry Pi mediana (ms/ventana) | Raspberry Pi RSS cargado (MB) | ESP32 latencia | ESP32 RAM |
|---|---:|---:|---:|---:|---|---|
| Naive Bayes | 0.703 | 0.773 | 4.187 | 149.2 | 278,932–280,215 (BMI270) | N/D |
| Random Forest | 0.845 | 0.783 | 15.472 | 166.6 | N/D | N/D |
| SVM RBF | 0.778 | 0.688 | 4.411 | 158.3 | N/D | N/D |
| CNN | 0.661 | 0.696 | 2.397 | 637.1 | N/D | N/D |
| LSTM | 0.081 | 0.329 | 30.053 | 641.0 | N/D | N/D |
| CNN+LSTM | 0.703 | 0.812 | 33.132 | 646.8 | N/D | N/D |

La latencia Naive Bayes es el rango observado en la captura física `inferencia/evidencias/b2/grafica_esp32.json` (ms por inferencia, BMI270). Es una muestra breve, no un benchmark completo con actividad etiquetada ni una comparación controlada entre modelos. N/D significa que no hay medición disponible.

## Interpretación y alcance

- Los dos F1 se calculan con esquemas de partición diferentes; no son mediciones intercambiables. La partición por sujeto es la referencia para generalización entre personas.
- `loaded_mb` es RSS residente reportado en la evidencia Raspberry Pi.
- `prueba_pc` reporta 720/720 clases iguales y tolerancias numéricas aprobadas. La evidencia física conserva solo la latencia observada para Naive Bayes; no se reportan estimaciones como si fueran mediciones.
- El modelo final CNN+LSTM aparece como `Stacking` en algunos nombres de artefactos.
