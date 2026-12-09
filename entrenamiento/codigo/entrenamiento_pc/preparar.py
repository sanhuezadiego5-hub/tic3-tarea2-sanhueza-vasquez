"""Contrato compartido: 200 Hz, 400x3, g, sin filtrado/rotación/relleno."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

FS=200
WINDOW=400
CLASSES=['Caminar','Trotar','Correr','Saltar','Quieto']

def windows(df, config, provenance, source):
    """Índices cero basados; fin exclusivo. Corta antes de formar ventanas."""
    rule=config['sources'][provenance]
    if rule['unit'] not in ('g','m/s2'): raise ValueError('Unidad sin confirmar')
    x=df[['ax','ay','az']].apply(pd.to_numeric,errors='coerce').to_numpy(dtype=np.float32)
    if rule['unit']=='m/s2': x=x/np.float32(9.80665)
    subjects=df.sujeto.astype(str).str.strip().to_numpy()
    labels=df.label.astype(str).str.strip().str.capitalize().to_numpy()
    if rule['clock']=='timestamp_ms': t=pd.to_numeric(df.timestamp,errors='coerce').to_numpy(dtype=float)
    elif rule['clock']=='t_s': t=pd.to_numeric(df.t_s,errors='coerce').to_numpy(dtype=float)*1000
    elif rule['clock']=='seq_nominal_confirmed':
        if not rule.get('nominal_sequence_confirmed'): raise ValueError('No se puede reconstruir reloj sin confirmar semántica de seq')
        t=pd.to_numeric(df.seq,errors='coerce').to_numpy(dtype=float)*5
    else: raise ValueError('Reloj sin confirmar')
    valid=np.isfinite(x).all(axis=1)&np.isfinite(t)&np.isin(labels,CLASSES)
    valid &= np.array([s in rule['identities'] and bool(rule['identities'][s]) for s in subjects])
    cuts=np.ones(len(df),dtype=bool)
    dt=np.diff(t)
    cuts[1:]=(dt<rule['min_dt_ms'])|(dt>rule['max_dt_ms'])|(subjects[1:]!=subjects[:-1])|(labels[1:]!=labels[:-1])|(~valid[:-1])
    if 'seq' in df:
        cuts[1:] |= np.diff(pd.to_numeric(df.seq,errors='coerce').to_numpy(dtype=float))!=1
    trim=config.get('capture_overrides',{}).get(source,config['trim'])
    start_n=round(trim['start_s']*FS); end_n=round(trim['end_s']*FS)
    if min(start_n,end_n)<0: raise ValueError('Recorte negativo')
    valid[:start_n]=False
    if end_n: valid[max(0,len(df)-end_n):]=False
    # Cada corte define un segmento; filas inválidas terminan cualquier segmento previo.
    segments=[]; start=None
    for i in range(len(df)):
        if start is not None and (cuts[i] or not valid[i]): segments.append((start,i)); start=None
        if valid[i] and start is None: start=i
    if start is not None: segments.append((start,len(df)))
    X,manifest=[],[]; remainder=0
    step=config['step_samples']
    if not 1<=step<=WINDOW: raise ValueError('Paso fuera de rango')
    for segment,(a,b) in enumerate(segments):
        used_end=a
        for j in range(a,b-WINDOW+1,step):
            X.append(x[j:j+WINDOW]); used_end=j+WINDOW
            manifest.append(dict(source=source,provenance=provenance,subject_csv=subjects[j],
                subject_id=rule['identities'][subjects[j]],label=labels[j],segment=segment,
                row_start=j,row_end_exclusive=j+WINDOW,t_start_ms=float(t[j]),t_last_ms=float(t[j+WINDOW-1])))
        remainder+=b-used_end
    return X,manifest,dict(rows=len(df),invalid_rows=int((~valid).sum()),segments=len(segments),windows=len(X),discarded_tail_samples=remainder)

def prepare(config_path, audit_path, out, provisional=False):
    config=json.loads(config_path.read_text()); audit=json.loads(audit_path.read_text())
    if not config['finalized'] and not provisional: raise ValueError('Decisiones pendientes: configuración no finalizada')
    if config['fs']!=FS or config['window_samples']!=WINDOW: raise ValueError('Contrato incorrecto')
    out.mkdir(parents=True,exist_ok=False)
    root=Path(config['root']); root=root if root.is_absolute() else (config_path.resolve().parent/root).resolve(); X=[]; manifest=[]; log=[]
    for r in audit['files_detail']:
        source=r['source']; p=root/source
        if hashlib.sha256(p.read_bytes()).hexdigest()!=r['sha256']: raise ValueError('CSV cambiado desde auditoría: '+source)
        if r['exclusions'] or r['provenance'] not in config['sources']:
            log.append(dict(source=source,excluded=r['exclusions'] or ['procedencia no habilitada'])); continue
        rule=config['sources'][r['provenance']]
        if not rule.get('enabled',False): log.append(dict(source=source,excluded=[rule.get('exclusion_reason','procedencia pendiente de confirmar')])); continue
        if not set(r.get('subjects',{})).issubset(rule['identities']): raise ValueError('Identidad sin resolver: '+source)
        xx,mm,info=windows(pd.read_csv(p),config,r['provenance'],source)
        capture=r['sha256'][:24]
        for m in mm: m.update(capture_id=capture,sha256=r['sha256'])
        X.extend(xx); manifest.extend(mm); log.append(dict(source=source,**info))
    if not X: raise ValueError('Sin ventanas válidas')
    for i,m in enumerate(manifest): m['window_id']=i
    matrix=np.stack(X).astype(np.float32)
    assert matrix.shape[1:]==(400,3) and np.isfinite(matrix).all()
    np.savez_compressed(out/'ventanas.npz',X=matrix,y=np.array([CLASSES.index(m['label']) for m in manifest]))
    pd.DataFrame(manifest).to_csv(out/'manifiesto.csv',index=False)
    (out/'config.json').write_text(json.dumps(config,indent=2,ensure_ascii=False))
    (out/'preparacion.json').write_text(json.dumps(dict(provisional=provisional,files=log),indent=2,ensure_ascii=False))
    print('Ventanas:',matrix.shape,'provisional:',provisional)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--config',type=Path,required=True); p.add_argument('--audit',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--provisional',action='store_true'); a=p.parse_args(); prepare(a.config,a.audit,a.out,a.provisional)
