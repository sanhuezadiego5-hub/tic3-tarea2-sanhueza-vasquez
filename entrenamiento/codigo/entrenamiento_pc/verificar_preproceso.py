"""Casos de frontera: no son datos de entrenamiento."""
import copy, json
from pathlib import Path
import numpy as np
import pandas as pd
from preparar import windows
from entrenar import splits

c=json.loads(Path(__file__).with_name('config_solo_prueba.json').read_text())
def frame(n):
    return pd.DataFrame(dict(timestamp=np.arange(n)*5,sujeto=['Diegosan']*n,ax=np.ones(n),ay=np.zeros(n),az=np.zeros(n),label=['Caminar']*n))

d=frame(800); x,m,r=windows(d,c,'Diegosan','test.csv'); assert len(x)==2 and m[-1]['row_end_exclusive']==800
# Un hueco dentro de la primera ventana evita concatenar ambos lados.
d=frame(800); d.loc[200:,'timestamp']+=5
x,m,r=windows(d,c,'Diegosan','test.csv'); assert len(x)==1 and m[0]['row_start']==200
# Una muestra inválida no se borra para pegar artificialmente los extremos.
d=frame(800); d.loc[200,'ax']=np.nan
x,m,r=windows(d,c,'Diegosan','test.csv'); assert len(x)==1 and m[0]['row_start']==201
# Una transición de etiqueta termina el segmento.
d=frame(800); d.loc[200:,'label']='Correr'
x,m,r=windows(d,c,'Diegosan','test.csv'); assert len(x)==1 and m[0]['row_start']==200 and m[0]['label']=='Correr'
# Una captura incompleta no se rellena.
assert len(windows(frame(399),c,'Diegosan','test.csv')[0])==0
cc=copy.deepcopy(c); cc['trim']={'start_s':1,'end_s':1}
x,m,r=windows(frame(800),cc,'Diegosan','test.csv'); assert len(x)==1 and m[0]['row_start']==200
# Duplicados temporales y salto de sujeto también deben cortar.
d=frame(800); d.loc[200,'timestamp']=d.loc[199,'timestamp']
x,m,r=windows(d,c,'Diegosan','test.csv'); assert all(not(z['row_start']<200<z['row_end_exclusive']) for z in m)
cc=copy.deepcopy(c); cc['sources']['Diegosan']['identities']['Otro']='Otro'
d=frame(800); d.loc[200:,'sujeto']='Otro'
x,m,r=windows(d,cc,'Diegosan','test.csv'); assert len(x)==1 and m[0]['row_start']==200
# Metadatos de capturas reales: separaciones sin intersecciones.
p=Path(__file__).resolve().parents[1]/'resultados_pc_20261111_01/preparado_solo_prueba/manifiesto.csv'
m=pd.read_csv(p)
for protocol in ['sujeto','azar_captura']:
    idx,mode=splits(m,c,protocol)
    groups={k:set(m.iloc[v].capture_id) for k,v in idx.items()}
    assert not(groups['train']&groups['val'] or groups['train']&groups['test'] or groups['val']&groups['test'])
    assert all(set(m.iloc[v].label)=={'Caminar','Trotar','Correr','Saltar','Quieto'} for v in idx.values())
print('10 verificaciones de frontera y separación: OK')
