# CSV de aceleración

Fuente de verdad: `contexto_tarea2.md`, en la raíz del proyecto local y de la Raspberry.

Contrato invariable: **200 Hz**, **2000 ms**, **400 muestras XYZ por ventana**,
aceleración **±8 g**, paralelo, TCP y binario. No se adquiere ni guarda velocidad angular.
Una captura completa contiene 4000 muestras / 10 ventanas. Una parada anticipada
descarta la última ventana incompleta; no se interpolan ni rellenan muestras.

```csv
timestamp,sujeto,ax,ay,az,label
```

`ax,ay,az` representan a_x,a_y,a_z en g. `timestamp` representa milisegundos
nominales desde la primera muestra (pasos de 5 ms). Etiquetas: Caminar, Trotar,
Correr, Saltar y Quieto. Solo se publica un dataset de ventanas completas,
continuas y válidas. Los bloques originales se conservan en binario y cada
bloque recibe un CSV adicional antes del ACK TCP persistente.

Al finalizar se guarda automáticamente el CSV completo en
`/home/raccoon/tic3/muestras_entrenamiento/<sujeto>/<actividad>/`, con un nombre
único por sesión y enlace de descarga en la GUI. Los archivos históricos se
conservan; no se convierten automáticamente al nuevo contrato.
