"""Entrenamiento PC a partir de ventanas auditadas. Nunca usa CSV sintético."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('TF_NUM_INTRAOP_THREADS','2')
os.environ.setdefault('TF_NUM_INTEROP_THREADS','1')
os.environ.setdefault('MPLCONFIGDIR','/tmp/tarea2-matplotlib')
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL','2')
import argparse, importlib.util, json, random, subprocess, sys, time, hashlib, shutil
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.base import clone
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, classification_report, confusion_matrix, ConfusionMatrixDisplay
from preparar import CLASSES

BASE=Path(__file__).resolve().parents[1]/'ML_TIC3/1_raspberry/entrenamiento'
def load(name,file):
    spec=importlib.util.spec_from_file_location(name,BASE/file); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

def splits(m,c,protocol):
    rng=np.random.default_rng(c['seed'])
    capture=m.drop_duplicates('capture_id')[['capture_id','subject_id','label']]
    if protocol=='sujeto':
        test=set(c['test_subjects']); val=set(c['val_subjects'])
        if not test or test&val: raise ValueError('Indicar sujetos de test y val disjuntos')
        if not test|val <= set(capture.subject_id): raise ValueError('Sujeto solicitado ausente')
        cap_test=set(capture.loc[capture.subject_id.isin(test),'capture_id'])
        remaining=capture.loc[~capture.subject_id.isin(test)]
        if val:
            cap_val=set(remaining.loc[remaining.subject_id.isin(val),'capture_id'])
            cap_train=set(remaining.loc[~remaining.subject_id.isin(val),'capture_id'])
            mode='train/val/test por sujeto'
        else:
            # Con dos sujetos: prueba independiente, validación por capturas del sujeto de train.
            cap_train,cap_val=set(),set()
            for _, group in remaining.groupby('label'):
                ids=group.capture_id.to_numpy().copy(); rng.shuffle(ids)
                if len(ids)<2: raise ValueError('Faltan capturas para separar train/val')
                n=max(1,round(len(ids)*0.2)); cap_val.update(ids[:n]); cap_train.update(ids[n:])
            mode='test por sujeto; train/val por capturas (sujetos insuficientes para tres grupos)'
    else:
        # Aleatoriedad sobre capturas completas estratificada por actividad, jamás sobre ventanas.
        tr,te=train_test_split(capture,test_size=0.2,stratify=capture.label,random_state=c['seed'])
        tr,va=train_test_split(tr,test_size=0.25,stratify=tr.label,random_state=c['seed'])
        cap_train=set(tr.capture_id); cap_val=set(va.capture_id); cap_test=set(te.capture_id)
        mode='al azar por capturas completas estratificadas; puede compartir sujetos'
    groups={'train':cap_train,'val':cap_val,'test':cap_test}
    if any(groups[a]&groups[b] for a,b in [('train','val'),('train','test'),('val','test')]): raise AssertionError('Fuga por captura')
    idx={k:np.flatnonzero(m.capture_id.isin(v)) for k,v in groups.items()}
    for k,ix in idx.items():
        if not len(ix): raise ValueError('Partición vacía '+k)
        if k=='train' and set(m.iloc[ix].label)!=set(CLASSES): raise ValueError('Faltan clases en entrenamiento')
    if protocol=='sujeto':
        if set(m.iloc[idx['train']].subject_id)&set(m.iloc[idx['test']].subject_id): raise AssertionError('Fuga por sujeto')
        if val and set(m.iloc[idx['train']].subject_id)&set(m.iloc[idx['val']].subject_id): raise AssertionError('Fuga por sujeto train/val')
    return idx,mode

def evaluate(name,predict,inputs,y,indices,out,train_seconds,preprocess_one,model_bytes):
    result={'modelo':name,'train_seconds':train_seconds,'model_bytes':model_bytes}
    for part,ix in indices.items():
        xx=inputs[part]; actual=y[ix]; pred=predict(xx)
        result.update({f'accuracy_{part}':float(accuracy_score(actual,pred)),f'balanced_accuracy_{part}':float(balanced_accuracy_score(actual,pred)),f'f1_macro_{part}':float(f1_score(actual,pred,labels=range(5),average='macro',zero_division=0))})
        report=classification_report(actual,pred,labels=range(5),target_names=CLASSES,output_dict=True,zero_division=0)
        (out/f'{name}_{part}_reporte.json').write_text(json.dumps(report,indent=2))
        pd.DataFrame({'window_id':ix,'real':actual,'pred':pred}).to_csv(out/f'{name}_{part}_predicciones.csv',index=False)
        cm=confusion_matrix(actual,pred,labels=range(5)); np.save(out/f'{name}_{part}_confusion.npy',cm)
        fig,ax=plt.subplots(figsize=(7,6)); ConfusionMatrixDisplay(cm,display_labels=CLASSES).plot(ax=ax,colorbar=False); ax.set_title(name+' / '+part); fig.tight_layout(); fig.savefig(out/f'{name}_{part}_confusion.png',dpi=110); plt.close(fig)
    # Latencia serial de una ventana real, incluye transformaciones y llamada al modelo.
    sample=int(indices['test'][0]); predict(preprocess_one(sample))
    elapsed=[]
    for _ in range(10):
        t=time.perf_counter(); predict(preprocess_one(sample)); elapsed.append((time.perf_counter()-t)*1000)
    result['inferencia_ms_por_ventana_mediana']=float(np.median(elapsed))
    return result

def main(a):
    prepared=a.prepared; c=json.loads((prepared/'config.json').read_text()); status=json.loads((prepared/'preparacion.json').read_text())
    if status['provisional'] and not a.smoke: raise ValueError('Datos provisionales: solo admiten --smoke')
    if not c['finalized'] and not a.smoke: raise ValueError('Configuración pendiente')
    out=a.out; out.mkdir(parents=True,exist_ok=False)
    snapshot=out/'codigo'; snapshot.mkdir()
    for code in Path(__file__).parent.glob('*.py'): shutil.copy2(code,snapshot/code.name)
    for code in BASE.glob('0[12]*.py'): shutil.copy2(code,snapshot/code.name)
    random.seed(c['seed']); np.random.seed(c['seed'])
    data=np.load(prepared/'ventanas.npz'); X=data['X']; y=data['y']; m=pd.read_csv(prepared/'manifiesto.csv')
    assert len(m)==len(y)==len(X) and X.shape[1:]==(400,3)
    idx,mode=splits(m,c,a.protocol)
    m['partition']=''
    for k,v in idx.items(): m.loc[v,'partition']=k
    m.to_csv(out/'particiones.csv',index=False)
    (out/'ejecucion.json').write_text(json.dumps(dict(config=c,protocol=a.protocol,split_mode=mode,smoke=a.smoke,classes=CLASSES,prepared=str(prepared.resolve()),seed=c['seed'],source_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in BASE.glob('0[12]*.py')}),indent=2))
    (out/'requirements-lock.txt').write_text(subprocess.check_output([sys.executable,'-m','pip','freeze'],text=True))
    classic=load('classic','01_clasificadores_clasicos.py'); classic.FS=200
    features=classic.tabla_caracteristicas(X)
    (out/'orden_caracteristicas.json').write_text(json.dumps(list(features.columns),indent=2))
    rows=[]
    selected=c.get('modelos_ml',['Naive Bayes','Random Forest','SVM (RBF)'])
    if len(selected)!=len(set(selected)) or not set(selected)<=set(classic.MODELOS): raise ValueError('Selección ML inválida')
    if c.get('modelos_dl',['CNN','LSTM','Stacking'])!=['CNN','LSTM','Stacking']: raise ValueError('Se requieren CNN, LSTM y CNN+LSTM del proyecto')
    for name,template in classic.MODELOS.items():
        if name not in selected: continue
        safe=name.replace(' ','_').replace('(','').replace(')','')
        model=make_pipeline(StandardScaler(),clone(template))
        t=time.perf_counter(); model.fit(features.iloc[idx['train']],y[idx['train']]); secs=time.perf_counter()-t
        path=out/(safe+'.joblib'); joblib.dump(model,path)
        row=evaluate(safe,model.predict,{k:features.iloc[v] for k,v in idx.items()},y,idx,out,secs,lambda i:classic.tabla_caracteristicas(X[i:i+1]),path.stat().st_size)
        rows.append(row); pd.DataFrame(rows).to_csv(out/'comparacion.csv',index=False); print(safe,'completado',flush=True)
    if a.classic_only: return
    import tensorflow as tf
    tf.config.threading.set_intra_op_parallelism_threads(2); tf.config.threading.set_inter_op_parallelism_threads(1)
    tf.keras.utils.set_random_seed(c['seed']); tf.config.experimental.enable_op_determinism()
    deep=load('deep','02_clasificadores_deep.py'); deep.FS=200; deep.TAM_VENTANA=400
    train=X[idx['train']]; mean=train.reshape(-1,3).mean(axis=0); std=train.reshape(-1,3).std(axis=0)+1e-8
    limits=[(float(train[:,:,e].min()),float(train[:,:,e].max())) for e in range(3)]
    seq={k:((X[v]-mean)/std).astype(np.float32) for k,v in idx.items()}
    images={k:deep.ventanas_a_imagenes(X[v],limits) for k,v in idx.items()}
    pre=dict(fs=200,window_samples=400,channels=['ax','ay','az'],unit='g',classes=CLASSES,mean=mean.tolist(),std=std.tolist(),gaf_limits=limits,gaf_size=32,paa='numpy.array_split: segmentos de 13/12 muestras; promedio',gaf='cos(arccos(clip((PAA-min)/(max-min+1e-8),0,1))_i + phi_j)',filter=None,rotation=None,gravity_removal=False,step_samples=c['step_samples'],trim=c['trim'],config=c)
    (out/'preprocesamiento.json').write_text(json.dumps(pre,indent=2))
    devices=[str(d) for d in tf.config.list_physical_devices()]
    (out/'dispositivos.json').write_text(json.dumps(devices,indent=2))
    cnn=deep.crear_cnn(5); lstm=deep.crear_lstm(5)
    for name,model,inputs in [('CNN',cnn,images),('LSTM',lstm,seq),('Stacking',None,None)]:
        if name=='Stacking':
            model=deep.crear_stacking(cnn,lstm,5,ajuste_fino=False)
            inputs={k:(images[k],seq[k]) for k in idx}
        model.compile(optimizer=tf.keras.optimizers.Adam(c['learning_rate']),loss='sparse_categorical_crossentropy',metrics=['accuracy'])
        def dataset(part,shuffle=False):
            ds=tf.data.Dataset.from_tensor_slices((inputs[part],y[idx[part]]))
            if shuffle: ds=ds.shuffle(len(idx[part]),seed=c['seed'])
            opts=tf.data.Options(); opts.threading.private_threadpool_size=1; opts.threading.max_intra_op_parallelism=1
            return ds.batch(c['batch_size']).with_options(opts)
        stop=tf.keras.callbacks.EarlyStopping(monitor='val_loss',patience=c['patience'],restore_best_weights=True)
        t=time.perf_counter()
        history=model.fit(dataset('train',True),validation_data=dataset('val'),epochs=1 if a.smoke else c['epochs'],shuffle=False,callbacks=[stop,tf.keras.callbacks.CSVLogger(str(out/(name+'_historial.csv')))],verbose=2)
        seconds=time.perf_counter()-t
        path=out/(name+'.keras'); model.save(path)
        # Inferencia por lotes pequeños mantiene memoria limitada sin colas de tf.data.
        compiled_call=tf.function(lambda xx: model(xx,training=False),reduce_retracing=True)
        def predict(xx):
            n=len(xx[0]) if isinstance(xx,tuple) else len(xx)
            pp=[]
            for j in range(0,n,16):
                batch=tuple(z[j:j+16] for z in xx) if isinstance(xx,tuple) else xx[j:j+16]
                pp.append(compiled_call(batch).numpy().argmax(axis=1))
            return np.concatenate(pp)
        def one(i):
            raw=X[i:i+1]; s=((raw-mean)/std).astype(np.float32)
            if name=='LSTM': return s
            img=deep.ventanas_a_imagenes(raw,limits)
            return img if name=='CNN' else (img,s)
        row=evaluate(name,predict,inputs,y,idx,out,seconds,one,path.stat().st_size); row['parameters']=model.count_params(); row['epochs_run']=len(history.history['loss']); rows.append(row)
        (out/(name+'_arquitectura.json')).write_text(model.to_json())
        fig,axes=plt.subplots(1,2,figsize=(11,4))
        for key in ['loss','val_loss']: axes[0].plot(history.history[key],label=key)
        for key in ['accuracy','val_accuracy']: axes[1].plot(history.history[key],label=key)
        for ax in axes: ax.legend(); ax.set_xlabel('Época')
        fig.tight_layout(); fig.savefig(out/(name+'_curvas.png')); plt.close(fig)
        pd.DataFrame(rows).to_csv(out/'comparacion.csv',index=False)
    table=pd.DataFrame(rows).sort_values('f1_macro_val',ascending=False)
    winner=table.iloc[0]['modelo']
    text=['# Resultados '+('DE PRUEBA BREVE' if a.smoke else 'de entrenamiento completo'),'','Protocolo: '+mode,f'Selección exclusivamente por F1 macro de validación: {winner}.','',table.to_string(index=False),'','Limitaciones: dataset pequeño; faltan 180 s por clase y persona. Comparación al azar usa capturas completas; sujetos pueden aparecer en más de una partición. Si faltan clases en test, F1 macro mantiene las cinco clases y balanced accuracy promedia únicamente clases presentes. Latencia medida en PC, incluye preprocesamiento, lote de una ventana, 10 repeticiones después de calentamiento; no representa Raspberry/ESP32. Stacking congela embeddings de CNN/LSTM según proyecto original. No se exporta a C ni TFLite.']
    (out/'INFORME.md').write_text('\n'.join(text)+'\n')
    (out/'COMPLETADO.json').write_text(json.dumps(dict(smoke=a.smoke,models=len(rows),winner_validation=winner),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--prepared',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--protocol',choices=['sujeto','azar_captura'],required=True); p.add_argument('--smoke',action='store_true'); p.add_argument('--classic-only',action='store_true'); main(p.parse_args())
