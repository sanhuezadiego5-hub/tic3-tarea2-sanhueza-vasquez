"""Informe conjunto sin seleccionar hiperparámetros a partir de test."""
import os
os.environ.setdefault("MPLCONFIGDIR","/tmp/tarea2-matplotlib")
import argparse,json,shutil
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from preparar import CLASSES

def compare(subject,random,out):
    out.mkdir(parents=True,exist_ok=False)
    shutil.copy2(Path(__file__),out/"comparar.py")
    for p in [subject,random]:
        status=json.loads((p/'COMPLETADO.json').read_text())
        assert status['models'] in (6,8) and not status['smoke']
        assert (p/'verificacion_recarga.json').exists()
    frames={name:pd.read_csv(p/'comparacion.csv') for name,p in [('sujeto',subject),('azar_captura',random)]}
    run=json.loads((subject/'ejecucion.json').read_text())
    aliases=run['config'].get('model_display_names',{})
    n_models=len(frames['sujeto'])
    assert len(frames['azar_captura'])==n_models
    activity_rows=[]
    for protocol,path in [('sujeto',subject),('azar_captura',random)]:
        for model in frames[protocol].modelo:
            for part in ['train','val','test']:
                metrics=json.loads((path/f'{model}_{part}_reporte.json').read_text())
                for activity in CLASSES:
                    activity_rows.append(dict(protocolo=protocol,modelo=aliases.get(model,model),modelo_origen=model,particion=part,actividad=activity,**metrics[activity]))
    pd.DataFrame(activity_rows).to_csv(out/'metricas_por_actividad.csv',index=False)
    table=frames['sujeto'].merge(frames['azar_captura'],on='modelo',suffixes=('_sujeto','_azar_captura'))
    table['modelo_origen']=table['modelo']
    table['modelo']=table['modelo'].replace(aliases)
    table.to_csv(out/('comparacion_seis_modelos.csv' if n_models==6 else 'comparacion_ocho_modelos.csv'),index=False)
    columns=['modelo','f1_macro_test_azar_captura','f1_macro_test_sujeto','accuracy_test_sujeto','balanced_accuracy_test_sujeto','train_seconds_sujeto','inferencia_ms_por_ventana_mediana_sujeto','model_bytes_sujeto']
    short=table[columns]
    run=json.loads((subject/'ejecucion.json').read_text())
    prepared=Path(run['prepared']); config=run['config']
    manifest=pd.read_csv(subject/'particiones.csv')
    prep=json.loads((prepared/'preparacion.json').read_text())
    raw_rows=sum(f.get('rows',0) for f in prep['files'] if 'excluded' not in f)
    subject_names=', '.join(sorted(manifest.subject_id.unique()))
    scope=f"Ámbito: {manifest.capture_id.nunique()} capturas, {raw_rows:,} muestras originales elegibles, {len(manifest)} ventanas de 400×3 en g a 200 Hz nominales. Sujetos: {subject_names}. Recorte cero y paso 400, sin solapamiento. Sin filtrado, rotación, eliminación de gravedad, interpolación ni relleno. Se conservan giros durante Correr sin marcas temporales."
    sensor_note=('S01/S02 se incorporan tras confirmación del usuario de orientación consistente. Sus ejes en m/s² se dividen por 9.80665; se conservan t_s y seq para verificar continuidad. Los originales no se modifican. La tasa efectiva de sensores ronda 202 Hz frente a 200 Hz nominales; se conserva el contrato de 400 muestras sin remuestrear.' if config['sources'].get('sensores',{}).get('enabled') else 'S01/S02 quedan excluidos por montaje pendiente en esta ejecución histórica.')
    lines=[f'# Evaluación de {n_models} modelos entrenados en PC','',scope,'',sensor_note,'','## Comparación en prueba','', '| Modelo | F1 azar por captura | F1 por sujeto | Accuracy por sujeto | Balanced accuracy por sujeto | Entrenamiento s | Latencia ms/ventana PC | Archivo bytes |','|---|---:|---:|---:|---:|---:|---:|---:|']
    overview=pd.crosstab(manifest.subject_id,manifest.label).reindex(columns=CLASSES,fill_value=0)
    overview['Total']=overview.sum(axis=1)
    overview.to_csv(out/'ventanas_por_sujeto_actividad.csv')
    dataset_table='| Sujeto | '+' | '.join(CLASSES+['Total'])+' |\n|---|'+'---:|'*6+'\n'+'\n'.join('| '+str(sid)+' | '+' | '.join(str(int(v)) for v in row)+' |' for sid,row in overview.iterrows())
    lines[lines.index('## Comparación en prueba'):lines.index('## Comparación en prueba')]=['## Cobertura del dataset','',dataset_table,'']
    for _,r in short.iterrows():
        lines.append('| '+str(r['modelo'])+' | '+' | '.join(str(int(r[k])) if k=='model_bytes_sujeto' else f'{float(r[k]):.4f}' for k in columns[1:])+' |')
    lines+=['','La tabla metricas_por_actividad.csv reúne precision, recall, F1 y soporte de las cinco actividades para los modelos seleccionados y ambos protocolos. Todas las métricas por actividad y matrices con orden Caminar/Trotar/Correr/Saltar/Quieto están en las carpetas de cada protocolo. F1 macro incluye las cinco clases. Latencia serial incluye características o GAF/normalización y predicción, mediana de 10 repeticiones tras calentamiento; mide este PC, no hardware de despliegue. Tamaño de archivo no equivale a RAM. Tiempo de stacking en tabla es incremental: requiere entrenar antes CNN y LSTM.']
    for name,p in [('sujeto',subject),('azar_captura',random)]:
        f=frames[name]; best=f.loc[f.f1_macro_val.idxmax()]; ties=f.loc[np.isclose(f.f1_macro_val,f.f1_macro_val.max()),'modelo'].tolist()
        lines += ['',f'## Protocolo {name}','',f"Modelo seleccionado por F1 macro de validación: {best['modelo']} ({best['f1_macro_val']:.4f}). Empates en el máximo: {', '.join(ties)}. Desempate estable por orden predefinido de modelos, sin usar test."]
        m=pd.read_csv(p/'particiones.csv'); counts=pd.crosstab(m.label,m.partition).reindex(CLASSES,fill_value=0)
        for part in ['train','val','test']:
            subjects=', '.join(sorted(m.loc[m.partition==part,'subject_id'].unique()))
            absent=[cl for cl in CLASSES if counts.loc[cl,part]==0]
            lines += ['',f"{part}: {int(counts[part].sum())} ventanas; sujetos: {subjects}; clases ausentes: {', '.join(absent) if absent else 'ninguna'}."]
            if part=='val' and absent:
                lines += ['Advertencia: F1 macro conserva las cinco clases; las ausentes reciben F1=0. Validación no permite medir ni seleccionar rendimiento en esas clases, y su máximo F1 macro se reduce. Balanced accuracy solo promedia las clases presentes.']

        lines += ['','Ventanas por actividad y partición:','','| Actividad | Train | Validación | Prueba |\n|---|---:|---:|---:|\n'+'\n'.join(f"| {cl} | {int(counts.loc[cl,'train'])} | {int(counts.loc[cl,'val'])} | {int(counts.loc[cl,'test'])} |" for cl in CLASSES),'']
        for _,r in f.iterrows():
            model=r['modelo']; report=json.loads((p/f'{model}_test_reporte.json').read_text()); worst=min(CLASSES,key=lambda c:report[c]['f1-score'])
            cm=np.load(p/f'{model}_test_confusion.npy'); off=cm.copy(); np.fill_diagonal(off,0); i,j=np.unravel_index(off.argmax(),off.shape)
            err=f'{CLASSES[i]} → {CLASSES[j]}: {off[i,j]} ventanas' if off.max() else 'sin errores observados'
            epoch=f"; {int(r['epochs_run'])} épocas DL" if pd.notna(r.get('epochs_run')) else ''
            lines += [f"- {model}: F1 train={r['f1_macro_train']:.3f}, val={r['f1_macro_val']:.3f}, test={r['f1_macro_test']:.3f}; menor F1 por clase: {worst}={report[worst]['f1-score']:.3f}; mayor confusión: {err}{epoch}."]
    subj_parts=pd.read_csv(subject/'particiones.csv'); random_parts=pd.read_csv(random/'particiones.csv')
    n_subj=int((subj_parts.partition=='train').sum()); n_random=int((random_parts.partition=='train').sum())
    lines+=['','## Interpretación y limitaciones','',
        f'Los protocolos difieren en sujetos y tamaño de entrenamiento ({n_subj} frente a {n_random} ventanas). La diferencia de resultados no aísla el efecto de cambiar de persona. Por sujeto se aplica: {run["split_mode"]}. Es una sola partición; no equivale a validar todas las combinaciones de personas. Los resultados previos de prueba con Vichovas ya se observaron en una ejecución anterior; este holdout se mantiene fijo y no se ajustaron hiperparámetros ni épocas a partir de sus resultados.',
        'Las clases no tienen la misma cobertura por persona: solo Diegosan y Vichovas aportan Quieto. Con cuatro sujetos no es posible tener Quieto en tres particiones disjuntas por sujeto; se preserva la independencia y se documentan las clases ausentes en validación. Los valores altos al azar pueden aprovechar que las mismas personas aparecen en varias particiones, aun conservando capturas completas.',
        'Las capturas de 60 o 120 s aportan aproximadamente tres o seis veces más ventanas que una de 20 s: las métricas por ventana dan mayor peso a los archivos largos. No se cambian ponderaciones de los clasificadores originales. Las ventanas de una captura están correlacionadas. F1 macro y balanced accuracy ayudan a describir desbalances, pero no sustituyen el soporte de cada clase. Las confusiones anteriores son observadas; atribuirlas a giros, estilo o montaje requeriría más evidencia.',
        'Ninguna persona/actividad cumple los 180 segundos exigidos. Entrenamiento completo significa ejecución con todos los registros elegibles disponibles, sin certificar el mínimo de adquisición.',
        'Se conservan las características y arquitecturas de los ML seleccionados y GAF/CNN, LSTM y fusión de embeddings congelados. Adam 1e-3, máximo 30 épocas, paciencia 6 por val_loss con mejores pesos restaurados; lote 16, semilla 42. Escaladores, normalización y límites GAF solo aprenden de train. Test no selecciona épocas ni hiperparámetros.',
        'Las pruebas breves previas se guardan separadas. No se entrenó regresión ni se exportó C/TFLite ni se desplegó inferencia.','',
        '## Reproducción','',
        'Ver Tarea_2/entrenamiento_pc/README_6modelos.md y config_final_6modelos.json para la selección vigente; la configuración exacta del entrenamiento de origen figura en ejecucion_origen.json cuando procede. Configuración exacta, código, dependencias y particiones se conservan en cada ejecución. Los modelos seleccionados de ambos protocolos pasaron verificación de recarga.']
    if run.get('training_performed_this_operation') is False:
        lines += ['', '## Procedencia de los modelos', '', 'Esta entrega selecciona seis modelos entrenados el 12 de noviembre de 2026, conservando pesos, transformadores, particiones y métricas. No se ejecutó un entrenamiento nuevo el 16 de noviembre: el cambio del enunciado elimina KNN y Árbol de Decisión sin cambiar las arquitecturas de los seis restantes. CNN+LSTM es la fusión de embeddings congelados denominada Stacking en el código original, no una red secuencial nueva. Ver SELECCION.json para hashes y origen.']
    lines=[line.replace('Stacking','CNN+LSTM') if isinstance(line,str) and 'denominada Stacking en el código original' not in line else line for line in lines]
    (out/'INFORME_FINAL.md').write_text('\n'.join(lines)+'\n')
    fig,ax=plt.subplots(figsize=(12,5)); x=np.arange(len(table))
    ax.bar(x-.19,table.f1_macro_test_azar_captura,.38,label='Azar por captura')
    ax.bar(x+.19,table.f1_macro_test_sujeto,.38,label='Sujeto independiente')
    ax.set_xticks(x,table.modelo,rotation=25,ha='right'); ax.set_ylim(0,1.05); ax.set_ylabel('F1 macro en prueba'); ax.legend(); ax.grid(axis='y',alpha=.2); fig.tight_layout(); fig.savefig(out/'comparacion_f1.png',dpi=140); plt.close(fig)
    print(short.to_string(index=False))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--subject',type=Path,required=True); p.add_argument('--random',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args(); compare(a.subject,a.random,a.out)
