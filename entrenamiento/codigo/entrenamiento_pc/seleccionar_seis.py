"""Entrega de seis modelos existentes; no reajusta pesos ni vuelve a entrenar."""
import argparse,hashlib,json,shutil
from pathlib import Path
import pandas as pd
MODELS=['Naive_Bayes','Random_Forest','SVM_RBF','CNN','LSTM','Stacking']
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def select(source,out,config_path):
    out.mkdir(parents=True,exist_ok=True)
    config=json.loads(config_path.read_text()); copied=[]
    source_prepared=source/'preparado'; prepared=out/'preparado'
    shutil.copytree(source_prepared,prepared)
    (prepared/'config.json').write_text(json.dumps(config,indent=2,ensure_ascii=False))
    for folder in ['completo_sujeto','completo_azar_captura']:
        src=source/folder; dst=out/folder; dst.mkdir(exist_ok=False)
        state=json.loads((src/'COMPLETADO.json').read_text()); assert not state['smoke'] and state['models']==8
        for p in src.iterdir():
            if not p.is_file(): continue
            selected=any(p.name.startswith(name+'_') or p.name in [name+'.joblib',name+'.keras'] for name in MODELS)
            shared=p.name in ['particiones.csv','orden_caracteristicas.json','requirements-lock.txt','preprocesamiento.json','dispositivos.json']
            if selected or shared:
                dest=dst/p.name; shutil.copy2(p,dest); assert sha(dest)==sha(p)
                copied.append(dict(source=str(p.resolve()),destination=str(dest.resolve()),sha256=sha(p)))
        table=pd.read_csv(src/'comparacion.csv'); table=table[table.modelo.isin(MODELS)].copy(); assert len(table)==6
        table.to_csv(dst/'comparacion.csv',index=False)
        original=json.loads((src/'ejecucion.json').read_text()); run=dict(original)
        run.update(config=config,prepared=str(prepared.resolve()),source_run=str(src.resolve()),training_performed_this_operation=False,selection_date='2026-11-16')
        (dst/'ejecucion.json').write_text(json.dumps(run,indent=2,ensure_ascii=False))
        (dst/'ejecucion_origen.json').write_text(json.dumps(original,indent=2,ensure_ascii=False))
        best=table.loc[table.f1_macro_val.idxmax(),'modelo']
        (dst/'COMPLETADO.json').write_text(json.dumps(dict(smoke=False,models=6,winner_validation=best,training_performed_this_operation=False,source_run=str(src.resolve())),indent=2))
        (dst/'INFORME.md').write_text('Selección de seis modelos del entrenamiento completo del 12-11-2026. No se reentrenó; se conservaron modelos, transformadores, métricas y particiones. CNN+LSTM mantiene el nombre técnico Stacking. Ver entrega/INFORME_FINAL.md de la carpeta superior.\n')
    record=dict(operation='seleccion_de_modelos_entrenados',training_performed=False,source=str(source.resolve()),models=MODELS,display_names=config['model_display_names'],specification=config['specification'],copied_files=copied,prepared_npz_sha256=sha(prepared/'ventanas.npz'))
    assert record['prepared_npz_sha256']==sha(source_prepared/'ventanas.npz')
    (out/'SELECCION.json').write_text(json.dumps(record,indent=2,ensure_ascii=False))
    print('Doce modelos seleccionados (seis por protocolo), pesos y dataset idénticos al origen; sin reentrenamiento.')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--source',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--config',type=Path,required=True); a=p.parse_args(); select(a.source,a.out,a.config)
