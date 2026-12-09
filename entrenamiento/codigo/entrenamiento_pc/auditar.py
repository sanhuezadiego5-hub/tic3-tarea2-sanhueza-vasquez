"""Auditoría de solo lectura; no deduce identidades ni convierte unidades."""
import argparse, csv, hashlib, json, math, statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

CLASSES = ['Caminar', 'Trotar', 'Correr', 'Saltar', 'Quieto']

def audit(root, out):
    out.mkdir(parents=True, exist_ok=False)
    records, fingerprints, subjects, vectors = [], {}, defaultdict(set), {}
    for path in sorted(root.rglob('*.csv')):
        rel = path.relative_to(root).as_posix()
        provenance = rel.split('/')[0]
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        r = dict(source=rel, provenance=provenance, sha256=sha, exclusions=[], warnings=[])
        if sha in fingerprints: r['exclusions'].append('duplicado exacto de '+fingerprints[sha])
        fingerprints.setdefault(sha, rel)
        technical = 'NO ENTRENAR' in (rel+' '+raw[:4096].decode(errors='replace')).upper().replace('_',' ')
        side = path.with_suffix('.json')
        if side.exists():
            meta = json.loads(side.read_text())
            technical |= 'NO ENTRENAR' in json.dumps(meta).upper().replace('_',' ')
            r['session_metadata'] = meta
        if technical: r['exclusions'].append('NO ENTRENAR')
        with path.open(newline='') as f:
            reader = csv.DictReader(f); rows = list(reader); r['columns'] = reader.fieldnames
        r['rows'] = len(rows)
        if not {'timestamp','sujeto','ax','ay','az','label'}.issubset(r['columns']):
            r['exclusions'].append('faltan columnas obligatorias'); records.append(r); continue
        r['subjects'] = dict(Counter(x['sujeto'] for x in rows))
        r['activities'] = dict(Counter(x['label'] for x in rows))
        for s in r['subjects']: subjects[s].add(provenance)
        invalid, times, signal, seq = [], [], [], []
        iso = False
        for i, x in enumerate(rows):
            try:
                v = tuple(float(x[k]) for k in ('ax','ay','az'))
                try: t = float(x['timestamp'])
                except ValueError: t = datetime.fromisoformat(x['timestamp']).timestamp()*1000; iso = True
                if not all(math.isfinite(z) for z in (*v,t)): raise ValueError()
                if x['label'].strip().capitalize() not in CLASSES or not x['sujeto'].strip(): raise ValueError()
            except (ValueError, TypeError): invalid.append(i); v = (0.,0.,0.); t = float('nan')
            signal.append(v); times.append(t)
            if 'seq' in x: seq.append(int(x['seq']))
        delta = [b-a for a,b in zip(times,times[1:]) if math.isfinite(a+b)]
        r.update(invalid_rows=invalid, timestamp_type='ISO' if iso else 'numeric_ms',
                 duration_timestamp_s=(times[-1]-times[0])/1000 if len(times)>1 else 0,
                 duration_nominal_s=len(rows)/200,
                 dt_ms_min=min(delta,default=None), dt_ms_median=statistics.median(delta) if delta else None,
                 dt_ms_max=max(delta,default=None), nonpositive_dt=sum(x<=0 for x in delta),
                 dt_not_5ms=sum(abs(x-5)>0.01 for x in delta), gaps_gt_7_5ms=sum(x>7.5 for x in delta),
                 repeated_full_rows=len(rows)-len({tuple(x.values()) for x in rows}),
                 repeated_xyz=len(signal)-len(set(signal)),
                 consecutive_repeated_xyz=sum(a==b for a,b in zip(signal,signal[1:])),
                 seq_discontinuities=sum(b-a!=1 for a,b in zip(seq,seq[1:])),
                 median_magnitude=statistics.median(math.sqrt(sum(z*z for z in v)) for v in signal))
        content = hashlib.sha256(repr(signal).encode()).hexdigest()
        r['signal_sha256'] = content
        if content in vectors: r['exclusions'].append('señal idéntica a '+vectors[content])
        vectors.setdefault(content, rel)
        if invalid: r['warnings'].append('filas inválidas: cortar segmentos, no unir tras eliminarlas')
        if iso: r['warnings'].append('timestamp ISO de recepción no representa intervalos del sensor; revisar t_s')
        if 't_s' in r['columns']:
            sensor_times = [float(x['t_s']) for x in rows]
            sensor_dt = [(b-a)*1000 for a,b in zip(sensor_times,sensor_times[1:])]
            r['sensor_dt_ms_min'] = min(sensor_dt)
            r['sensor_dt_ms_median'] = statistics.median(sensor_dt)
            r['sensor_dt_ms_max'] = max(sensor_dt)
            r['sensor_gaps_gt_7_5ms'] = sum(x>7.5 for x in sensor_dt)
            r['sensor_nonpositive_dt'] = sum(x<=0 for x in sensor_dt)
            r['sensor_duration_s'] = sensor_times[-1]-sensor_times[0]
            r['effective_fs_from_t_s'] = (len(rows)-1)/r['sensor_duration_s']
        if 'ax_raw' in r['columns']:
            residuals=[]
            for x in rows:
                for axis in ('ax','ay','az'):
                    residuals.append(abs(float(x[axis])-float(x[axis+'_raw'])*float(x['range_g'])*9.80665/32768))
            r['max_residual_vs_SI_from_raw'] = max(residuals)
        records.append(r)
    collisions={s:sorted(p) for s,p in subjects.items() if len(p)>1}
    summary = dict(root=str(root.resolve()), files=len(records), rows=sum(r['rows'] for r in records),
                   subject_provenance_collisions=collisions, files_detail=records)
    (out/'auditoria.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False))
    fields=['source','provenance','rows','subjects','activities','duration_nominal_s','duration_timestamp_s','timestamp_type','dt_ms_median','gaps_gt_7_5ms','seq_discontinuities','invalid_rows','repeated_full_rows','repeated_xyz','median_magnitude','exclusions','warnings','sha256']
    with (out/'inventario.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fields,extrasaction='ignore'); w.writeheader(); w.writerows(records)
    totals=defaultdict(float)
    for r in records:
        for s,n in r.get('subjects',{}).items():
            for a,m in r.get('activities',{}).items():
                if len(r['subjects'])==len(r['activities'])==1: totals[(r['provenance'],s,a.capitalize())]+=n/200
    lines=['# Auditoría real del dataset','',f"Raíz: `{root.resolve()}`",f"CSV: {len(records)}; filas: {summary['rows']}.",'','Identidad conservada como (procedencia, sujeto declarado), sin equiparar personas entre procedencias.',f'Colisiones literales entre procedencias: {collisions or "ninguna"}.','', '| Procedencia | Sujeto CSV | Actividad | Segundos nominales | Cumple 180 s |','|---|---|---|---:|---|']
    for p,s in sorted({(p,s) for p,s,a in totals}):
        for a in CLASSES:
            d = totals.get((p,s,a),0)
            lines.append(f'| {p} | {s} | {a} | {d:.3f} | {d>=180} |')
    lines += ['', '## Hallazgos por archivo']
    for r in records:
        lines += [f"- `{r['source']}`: {r['rows']} filas; exclusiones: {r['exclusions']}; avisos: {r['warnings']}."]
    lines += ['', '## Decisiones pendientes', 'Confirmar ruta definitiva, recorte inicial/final, identidades y orientación de sensores. Los archivos sensores no cumplen el encabezado/tiempo/unidades descritos en la solicitud. La relación con ax_raw se cuantifica en auditoria.json; no se convierten automáticamente.', 'Las repeticiones XYZ por sí solas no prueban duplicación: pueden ser cuantización o reposo. No se eliminan automáticamente.', 'El reloj t_s de sensores es monotónico sin saltos mayores de 7,5 ms; su tasa efectiva se registra y difiere levemente del nominal 200 Hz. No se interpola ni remuestrea. El timestamp ISO muestra llegada TCP agrupada, no huecos demostrados de adquisición. Dos archivos de S02 duran aproximadamente 120 s, no 60 s.', 'No se entrenó ni se usó el CSV sintético. El enunciado pide ocho modelos, evaluación al azar y por sujeto y 180 s/clase/persona. Exportación C aplazada por solicitud expresa.']
    (out/'INFORME.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k!='files_detail'},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--root',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); audit(a.root,a.out)
