"""Compara 120 ventanas reales: preproceso, salidas y clases oficiales."""
from pathlib import Path
import subprocess,json
import numpy as np
BASE=Path(__file__).resolve().parent
EXE=BASE.parents[1]/'ML_TIC3/2_esp32/prueba_pc/prueba_pc'
p=BASE/'paquetes';r=np.load(p/'referencias.npz');X=r['X'].astype('<f4').tobytes();manifest=json.loads((p/'manifest.json').read_text())
report=dict(windows=len(r['X']),numeric='C float32, no fast-math, no FMA contraction',
            classification_policy='orientation-independent Quieto gate then unchanged model',
            quiet_gate_windows=int(r['Naive_Bayes_quiet_gate'].sum()),models={})
def run(name,mode,n):
 z=subprocess.run([str(EXE),str(p/(name+'.bin')),mode],input=X,capture_output=True,check=True)
 return np.frombuffer(z.stdout,dtype='<f4').reshape(len(r['X']),n)
def metric(a,b):
 return dict(max_abs=float(np.max(np.abs(a-b))),max_scaled=float(np.max(np.abs(a-b)/np.maximum(1,np.abs(b)))))
f=run('Naive_Bayes','features',35);g=run('CNN','gaf',3072)
report['features']=metric(f,r['features']);report['gaf']=metric(g,r['gaf'].reshape(-1,3072))
passed=report['features']['max_scaled']<1e-3 and report['gaf']['max_abs']<1e-5
for name in manifest['models']:
 z=run(name,'predict',6);cl=z[:,0].astype(int);expected=r[name+'_class'];out=r[name+'_out']
 quiet=r['y']==4; gated=r[name+'_quiet_gate']
 met=metric(z[:,1:],out);met['class_matches']=int((cl==expected).sum())
 met['quiet_correct_before_gate']=int(((r[name+'_base_class']==4)&quiet).sum())
 met['quiet_correct_after_gate']=int(((cl==4)&quiet).sum())
 met['gate_false_positives']=int((gated&~quiet).sum())
 met['passed']=bool(np.array_equal(cl,expected) and met['max_abs']<1e-3)
 report['models'][name]=met;passed &= met['passed'];print(name,met,flush=True)
report['passed']=bool(passed);(BASE.parent/'evidencias/b2/prueba_pc.json').write_text(json.dumps(report,indent=2));print(report['features'],report['gaf']);raise SystemExit(0 if passed else 1)
