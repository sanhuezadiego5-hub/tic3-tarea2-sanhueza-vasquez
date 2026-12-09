"""RF7: exporta los seis artefactos oficiales a float32; nunca entrena."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import numpy as np
import joblib

ROOT = Path(__file__).resolve().parents[5]
NAMES = ['Naive_Bayes', 'SVM_RBF', 'Random_Forest', 'CNN', 'LSTM', 'Stacking']
QUIET_GATE = dict(mean_magnitude_min_g=0.80, mean_magnitude_max_g=1.20,
                  magnitude_std_max_g=0.04, window_samples=400)


def quiet_gate_mask(X):
    """Rotation-invariant static-window detector shared with b2_engine.c."""
    x = np.asarray(X, dtype=np.float32)
    magnitude = np.sqrt(np.sum(x * x, axis=2, dtype=np.float32))
    mean = magnitude.mean(axis=1, dtype=np.float32)
    sd = magnitude.std(axis=1, dtype=np.float32)
    return ((mean >= QUIET_GATE['mean_magnitude_min_g']) &
            (mean <= QUIET_GATE['mean_magnitude_max_g']) &
            (sd <= QUIET_GATE['magnitude_std_max_g']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT/'entrenamiento/modelos/completo_sujeto')
    parser.add_argument('--out', type=Path, default=ROOT/'inferencia/esp32/b2/paquetes')
    a = parser.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    pre = json.loads((a.source/'preprocesamiento.json').read_text())
    assert (pre['fs'], pre['window_samples'], pre['gaf_size']) == (200, 400, 32)
    import tensorflow as tf
    tf.config.threading.set_intra_op_parallelism_threads(2)
    tf.config.threading.set_inter_op_parallelism_threads(1)
    sys.path.insert(0, str(ROOT/'inferencia/raspi'))
    from b1.preprocessing import features, gaf
    order = json.loads((a.source/'orden_caracteristicas.json').read_text())
    run = json.loads((a.source/'ejecucion.json').read_text())
    prepared = ROOT/'entrenamiento/datos_preparados/ventanas.npz'
    data = np.load(prepared if prepared.exists() else Path(run['prepared'])/'ventanas.npz')
    import pandas as pd
    ids = pd.read_csv(a.source/'CNN_test_predicciones.csv').window_id.to_numpy()
    X = data['X'][ids].astype(np.float32)
    ref = dict(X=X, y=data['y'][ids], ids=ids,
               features=np.concatenate([features(x, order).to_numpy() for x in X]),
               gaf=np.concatenate([gaf(x, pre['gaf_limits']) for x in X]),
               seq=((X-np.array(pre['mean'],dtype=np.float32))/np.array(pre['std'],dtype=np.float32)).astype(np.float32))
    manifest = dict(preprocessing_sha256=hashlib.sha256((a.source/'preprocesamiento.json').read_bytes()).hexdigest(), feature_order_sha256=hashlib.sha256((a.source/'orden_caracteristicas.json').read_bytes()).hexdigest(), protocol='sujeto', source=str(a.source.resolve()), classes=pre['classes'], quiet_gate=QUIET_GATE, models={})
    for mid, name in enumerate(NAMES, 1):
        slots = {2:pre['mean'], 3:pre['std'], 4:pre['gaf_limits']}
        def put(i, value, kind='f'):
            slots[i] = np.asarray(value, dtype='<f4' if kind=='f' else '<i4')
        extension = '.joblib' if mid <= 3 else '.keras'
        path = a.source/(name+extension)
        if mid <= 3:
            model = joblib.load(path)
            scaler, m = [v for k,v in model.steps]
            put(0, scaler.mean_); put(1, scaler.scale_)
            f = ref['features']
            ref[name+'_class'] = model.predict(f if False else pd.DataFrame(f,columns=order)).astype(np.int32)
            if mid == 1:
                put(5,m.theta_); put(6,m.var_); put(7,np.log(m.class_prior_))
            elif mid == 2:
                put(14,m.support_vectors_);put(15,m.dual_coef_);put(16,m.intercept_);put(17,m.n_support_,'i');put(18,[m._gamma])
            else:
                feats=[]; thresholds=[]; left=[]; right=[]; probs=[]; roots=[]
                for tree in m.estimators_:
                    t=tree.tree_; off=len(feats);roots.append(off)
                    feats.extend(t.feature)
                    # RF consumes float32 after a float64 StandardScaler. Move
                    # split boundaries back to original feature coordinates,
                    # rounding downward to preserve <= for float32 inputs.
                    raw = t.threshold * scaler.scale_[np.maximum(t.feature,0)] + scaler.mean_[np.maximum(t.feature,0)]
                    rounded = raw.astype(np.float32)
                    rounded = np.where(rounded.astype(np.float64)>raw, np.nextafter(rounded,np.float32(-np.inf)),rounded)
                    thresholds.extend(rounded)
                    left.extend(np.where(t.children_left<0,-1,t.children_left+off))
                    right.extend(np.where(t.children_right<0,-1,t.children_right+off))
                    v=t.value[:,0,:];probs.extend(v/v.sum(axis=1,keepdims=True))
                for i,v,kind in [(8,feats,'i'),(9,thresholds,'f'),(10,left,'i'),(11,right,'i'),(12,probs,'f'),(13,roots,'i')]: put(i,v,kind)
            ref[name+'_out'] = (model.decision_function(pd.DataFrame(f,columns=order)) if mid==2 else model.predict_proba(pd.DataFrame(f,columns=order))).astype(np.float32)
        else:
            model=tf.keras.models.load_model(path,compile=False)
            cnn=model.get_layer('extractor_cnn') if mid==6 else model if mid==4 else None
            lstm=model.get_layer('extractor_lstm') if mid==6 else model if mid==5 else None
            if cnn:
                conv=[l for l in cnn.layers if isinstance(l,tf.keras.layers.Conv2D)]
                bn=[l for l in cnn.layers if isinstance(l,tf.keras.layers.BatchNormalization)]
                for j,(c,b) in enumerate(zip(conv,bn)):
                    for k,w in enumerate(c.get_weights()+b.get_weights()): put(20+j*6+k,w)
                for k,w in enumerate(cnn.get_layer('embedding_cnn').get_weights()):put(38+k,w)
                if mid==4:
                    for k,w in enumerate(cnn.layers[-1].get_weights()):put(40+k,w)
            if lstm:
                recurrent=[l for l in lstm.layers if isinstance(l,tf.keras.layers.LSTM)]
                for j,l in enumerate(recurrent):
                    for k,w in enumerate(l.get_weights()):put(42+j*3+k,w)
                for k,w in enumerate(lstm.get_layer('embedding_lstm').get_weights()):put(48+k,w)
                if mid==5:
                    for k,w in enumerate(lstm.layers[-1].get_weights()):put(50+k,w)
            if mid==6:
                dense=[l for l in model.layers if isinstance(l,tf.keras.layers.Dense)]
                for j,l in enumerate(dense):
                    for k,w in enumerate(l.get_weights()):put(52+j*2+k,w)
            inputs=ref['gaf'] if mid==4 else ref['seq'] if mid==5 else (ref['gaf'],ref['seq'])
            out=model(inputs,training=False).numpy()
            ref[name+'_out']=out;ref[name+'_class']=out.argmax(axis=1).astype(np.int32)
        official=pd.read_csv(a.source/(name+'_test_predicciones.csv'))
        if not np.array_equal(ids,official.window_id.to_numpy()) or not np.array_equal(ref[name+'_class'],official.pred.to_numpy()):
            raise ValueError('La referencia Python difiere de las clases oficiales: '+name)
        # Preserve the untouched model output for audit, then apply the same
        # orientation-independent Quieto override as the C engine.
        ref[name+'_base_class'] = ref[name+'_class'].copy()
        mask = quiet_gate_mask(X)
        ref[name+'_quiet_gate'] = mask
        ref[name+'_class'] = ref[name+'_class'].copy()
        ref[name+'_class'][mask] = 4
        ref[name+'_out'] = ref[name+'_out'].copy()
        ref[name+'_out'][mask] = 0.0
        ref[name+'_out'][mask, 4] = 1.0
        blob=bytearray(1024)
        for i,v in sorted(slots.items()):
            v=np.asarray(v,dtype='<f4') if not isinstance(v,np.ndarray) else v
            struct.pack_into('<II',blob,64+i*8,len(blob),v.size)
            blob.extend(v.tobytes())
        struct.pack_into('<8sIIII',blob,0,b'TIC3B2\0\0',1,mid,len(blob),64)
        target=a.out/(name+'.bin');target.write_bytes(blob)
        manifest['models'][name]=dict(id=mid,bytes=len(blob),sha256=hashlib.sha256(blob).hexdigest(),source_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        print(name,len(blob),flush=True)
    np.savez_compressed(a.out/'referencias.npz',**ref)
    (a.out/'manifest.json').write_text(json.dumps(manifest,indent=2))

if __name__=='__main__':main()
