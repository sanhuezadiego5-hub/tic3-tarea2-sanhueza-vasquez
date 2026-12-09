"""Copia seis artefactos oficiales y referencias de prueba sin cambiar pesos."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import numpy as np
import pandas as pd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    source, out = args.source.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    run = json.loads((source/'ejecucion.json').read_text())
    names = ['Naive_Bayes','Random_Forest','SVM_RBF','CNN','LSTM','Stacking']
    filenames = ['preprocesamiento.json','orden_caracteristicas.json','requirements-lock.txt']
    filenames += [n+('.joblib' if i<3 else '.keras') for i,n in enumerate(names)]
    for filename in filenames:
        shutil.copy2(source/filename,out/filename)
    prepared = Path(__file__).resolve().parents[1]/'datos_preparados/ventanas.npz'
    data = np.load(prepared if prepared.exists() else Path(run['prepared'])/'ventanas.npz')
    predictions = {}
    ids = None
    for name in names:
        frame = pd.read_csv(source/(name+'_test_predicciones.csv'))
        if ids is None:
            ids = frame.window_id.to_numpy()
        if not np.array_equal(ids,frame.window_id.to_numpy()):
            raise ValueError('Los modelos no comparten test')
        predictions[name] = frame.pred.to_numpy()
    sys.path.insert(0,str(Path(__file__).resolve().parent/'entrenamiento_pc'))
    from entrenar import load
    classic=load('classic_reference','01_clasificadores_clasicos.py')
    deep=load('deep_reference','02_clasificadores_deep.py')
    pre=json.loads((source/'preprocesamiento.json').read_text())
    X=data['X'][ids]
    seq=((X[:3]-np.array(pre['mean'],dtype=np.float32))/np.array(pre['std'],dtype=np.float32)).astype(np.float32)
    np.savez_compressed(out/'validacion.npz',X=X,y=data['y'][ids],window_ids=ids,
                        features=classic.tabla_caracteristicas(X[:3]).to_numpy(),
                        gaf=deep.ventanas_a_imagenes(X[:3],pre['gaf_limits']),seq=seq,**predictions)
    filenames += ['validacion.npz']
    manifest=dict(protocol=run['protocol'], source=str(source), fs=200, window_samples=400,
                  inference_step_samples=200,
                  sha256={f:hashlib.sha256((out/f).read_bytes()).hexdigest() for f in filenames})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(out)


if __name__=='__main__':
    main()
