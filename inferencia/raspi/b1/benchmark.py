"""RF12 Raspberry: test oficial, latencia total y RAM en procesos separados."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import platform
import importlib.metadata
from .engine import MODELS


def one(folder, name):
    from .engine import Engine
    engine = Engine(folder,name)
    from .preprocessing import features, gaf
    import numpy as np
    data = np.load(Path(folder)/'validacion.npz')
    for i,raw in enumerate(data['X'][:3]):
        np.testing.assert_allclose(features(raw,engine.order).to_numpy()[0],data['features'][i],rtol=1e-6,atol=1e-7)
        np.testing.assert_allclose(gaf(raw,engine.params['gaf_limits'])[0],data['gaf'][i],rtol=1e-6,atol=1e-7)
        np.testing.assert_allclose(((raw-engine.mean)/engine.std),data['seq'][i],rtol=1e-6,atol=1e-7)
    results = [engine.predict(raw) for raw in data['X']]
    pred = np.array([r['class_id'] for r in results])
    equal = np.array_equal(pred,data[name])
    if not equal:
        raise AssertionError(f'{name}: {np.count_nonzero(pred != data[name])} predicciones distintas de PC')
    timings = [engine.predict(data['X'][0])['inference_ms'] for _ in range(20)]
    f1=[]
    for label in range(5):
        tp=np.count_nonzero((data['y']==label)&(pred==label))
        denominator=np.count_nonzero(data['y']==label)+np.count_nonzero(pred==label)
        f1.append(2*tp/denominator if denominator else 0.)
    return dict(model=name,protocol=engine.protocol,test_windows=len(pred),
                pc_predictions_equal=bool(equal),preprocessing_equal=True,
                accuracy=float(np.mean(data['y']==pred)), f1_macro=float(np.mean(f1)),
                latency_median_ms=float(np.median(timings)),latency_p95_ms=float(np.percentile(timings,95)),
                baseline_mb=engine.baseline_mb,loaded_mb=engine.loaded_mb,
                delta_mb=engine.loaded_mb-engine.baseline_mb,
                peak_rss_mb=max(r['peak_rss_mb'] for r in results),load_ms=engine.load_ms,
                confidence_kind=results[0]['confidence_kind'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models',required=True)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--one',choices=list(MODELS))
    args=parser.parse_args()
    if args.one:
        print(json.dumps(one(args.models,args.one)))
        return
    args.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for name in MODELS:
        run=subprocess.run([sys.executable,'-m','b1.benchmark','--models',args.models,'--one',name],
                           capture_output=True,text=True,timeout=300)
        (args.out/(name+'.log')).write_text(run.stderr)
        if run.returncode:
            raise RuntimeError(name+': '+run.stderr[-3000:])
        row=json.loads(run.stdout.strip().splitlines()[-1])
        rows.append(row)
        print(json.dumps(row),flush=True)
        (args.out/'benchmark.json').write_text(json.dumps(rows,indent=2))
    with (args.out/'benchmark.csv').open('w') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    versions={}
    for package in ['numpy','scipy','joblib','scikit-learn','tensorflow','tensorflow-cpu','keras','pandas','PyQt6','psutil']:
        try: versions[package]=importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError: versions[package]=None
    (args.out/'entorno.json').write_text(json.dumps(dict(python=sys.version,platform=platform.platform(),versions=versions),indent=2))


if __name__=='__main__':
    main()
