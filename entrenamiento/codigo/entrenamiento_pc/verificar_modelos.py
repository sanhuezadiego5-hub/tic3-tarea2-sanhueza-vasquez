"""Recarga artefactos y contrasta predicciones almacenadas; no despliega inferencia."""
import os
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL','2')
os.environ.setdefault('TF_NUM_INTRAOP_THREADS','2')
os.environ.setdefault('TF_NUM_INTEROP_THREADS','1')
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from entrenar import load

def verify(out):
    run=json.loads((out/'ejecucion.json').read_text()); prepared=Path(run['prepared']); data=np.load(prepared/'ventanas.npz'); X=data['X']
    classic=load('classic_verify','01_clasificadores_clasicos.py'); classic.FS=200
    result={}
    for file in out.glob('*.joblib'):
        p=pd.read_csv(out/(file.stem+'_test_predicciones.csv')).iloc[:2]
        model=joblib.load(file); pred=model.predict(classic.tabla_caracteristicas(X[p.window_id.to_numpy()]))
        assert np.array_equal(pred,p.pred.to_numpy()), file.name
        result[file.name]='recarga y predicción coinciden'
    import tensorflow as tf
    deep=load('deep_verify','02_clasificadores_deep.py')
    params=json.loads((out/'preprocesamiento.json').read_text())
    for name in ['CNN','LSTM','Stacking']:
        tf.keras.backend.clear_session()
        model=tf.keras.models.load_model(out/(name+'.keras'),compile=False)
        p=pd.read_csv(out/(name+'_test_predicciones.csv')).iloc[:2]; raw=X[p.window_id.to_numpy()]
        seq=((raw-np.array(params['mean'],dtype=np.float32))/np.array(params['std'],dtype=np.float32)).astype(np.float32)
        img=deep.ventanas_a_imagenes(raw,params['gaf_limits'])
        inputs=img if name=='CNN' else seq if name=='LSTM' else (img,seq)
        predict=tf.function(lambda xx:model(xx,training=False))
        pred=predict(inputs).numpy().argmax(axis=1)
        assert np.array_equal(pred,p.pred.to_numpy()),name
        result[name+'.keras']='recarga y predicción coinciden'
    expected=json.loads((out/'COMPLETADO.json').read_text())['models']
    assert len(result)==expected, (len(result),expected)
    (out/'verificacion_recarga.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)); print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); verify(p.parse_args().out)
