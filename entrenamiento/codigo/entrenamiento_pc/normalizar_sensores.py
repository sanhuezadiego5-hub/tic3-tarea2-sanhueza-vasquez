"""Copia normalizada de seis columnas; registra confirmación o exclusión por montaje."""
import argparse,csv,hashlib,json
from pathlib import Path

def normalize(root,out,orientation_confirmed=False):
    out.mkdir(parents=True,exist_ok=False); manifest=[]
    for p in sorted((root/'sensores').rglob('*.csv')):
        q=out/p.name
        with p.open(newline='') as src,q.open('w',newline='') as dst:
            reader=csv.DictReader(src); writer=csv.DictWriter(dst,fieldnames=['timestamp','sujeto','ax','ay','az','label']); writer.writeheader(); n=0
            for row in reader:
                writer.writerow(dict(timestamp=float(row['t_s'])*1000,sujeto=row['sujeto'],ax=float(row['ax'])/9.80665,ay=float(row['ay'])/9.80665,az=float(row['az'])/9.80665,label=row['label'].capitalize())); n+=1
        manifest.append(dict(source=str(p.resolve()),sha256_original=hashlib.sha256(p.read_bytes()).hexdigest(),normalized=q.name,sha256_normalized=hashlib.sha256(q.read_bytes()).hexdigest(),rows=n,source_unit='m/s2',unit='g',divisor=9.80665,timestamp='t_s original ×1000: reloj de adquisición legado, no nominal ni recepción TCP',row_mapping='fila i de salida corresponde a fila i del CSV original, cabecera excluida',train_eligible=orientation_confirmed,reason='Montaje consistente confirmado por el usuario' if orientation_confirmed else 'Orientación y posición del sensor sin confirmar'))
    (out/'manifiesto.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False))
    if not orientation_confirmed: (out/'NO_ENTRENAR.txt').write_text('Copias normalizadas excluidas de entrenamiento hasta confirmar posición y orientación. No confundir con pruebas técnicas; estos registros son capturas reales con compatibilidad pendiente.\n')
    print(len(manifest),'archivos normalizados; montaje confirmado:',orientation_confirmed)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--root',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--montaje-confirmado',action='store_true'); a=p.parse_args(); normalize(a.root,a.out,a.montaje_confirmado)
