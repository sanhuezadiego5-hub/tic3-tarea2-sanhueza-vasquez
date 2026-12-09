"""RF12: real ESP32 inference of labelled dataset windows over TCP, with WiFi on.
Not a live activity accuracy assessment. Run on Raspberry after B2 service restart.
"""
import argparse
import json
from pathlib import Path
import statistics
import time
import urllib.request
import numpy as np


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url',default='http://127.0.0.1:8080')
    p.add_argument('--packages',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--windows',type=int,default=120)
    p.add_argument('--repeats',type=int,default=20)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    ref=np.load(a.packages/'referencias.npz')
    manifest=json.loads((a.packages/'manifest.json').read_text())
    def req(path,body=None):
        r=urllib.request.Request(a.url+path,data=(json.dumps(body).encode() if body else b'') if body is not None else None,
             headers={'Content-Type':'application/json','X-TIC3-Control':'1'},method='POST' if body is not None else 'GET')
        with urllib.request.urlopen(r,timeout=5) as f:return json.load(f)
    def wait(predicate,timeout=180):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            s=req('/api/inference')['esp32']
            if s.get('error'):raise RuntimeError(s['error'])
            if predicate(s):return s
            time.sleep(.03)
        raise TimeoutError('Estado B2 no confirmado')
    req('/api/stop',{})
    req('/api/inference/destination',{'destination':'esp32'})
    wait(lambda s:s['destination']=='esp32' and not s['pending_commands'])
    report=dict(source='dataset_replay_on_real_esp32_wifi_tcp',windows=a.windows,repeats=a.repeats,models={})
    for name,info in manifest['models'].items():
        print('LOAD',name,flush=True)
        req('/api/inference/model',{'model':name})
        loaded=wait(lambda s:s['active_model']==name and not s['loading'] and not s['pending_commands'])
        latencies=[];pred=[];diffs=[];mem=[];seq=None
        # One warmup, test windows, then repeated first window for RF12 timing.
        indices=[0]+list(range(a.windows))+[0]*a.repeats
        for pos,i in enumerate(indices):
            old=seq
            req('/api/b2/test',{'hex':ref['X'][i].astype('<f4').tobytes().hex()})
            state=wait(lambda s:not s['pending_commands'] and s.get('result') is not None and s['result']['source']=='dataset_replay_on_esp32' and s['result']['result_seq']!=old)
            r=state['result'];seq=r['result_seq']
            if 1<=pos<=a.windows:
                pred.append(r['class_id']);diffs.append(max(abs(x-y) for x,y in zip(r['out'],ref[name+'_out'][i])))
            if pos>a.windows:latencies.append(r['inference_ms']);mem.append(r['memory'])
            if pos%20==0:print(name,pos,'ms',r['inference_ms'],flush=True)
        matches=sum(int(x==y) for x,y in zip(pred,ref[name+'_class'][:a.windows]))
        row=dict(class_matches=matches,windows=a.windows,max_output_abs=float(max(diffs)),
                 median_ms=statistics.median(latencies),p95_ms=float(np.percentile(latencies,95)),max_ms=max(latencies),
                 free_internal_bytes=min(m['free'] for m in mem),minimum_internal_bytes=min(m['minimum'] for m in mem),
                 largest_internal_block_bytes=min(m['largest'] for m in mem),engine_static_bytes=mem[-1]['engine_static'],
                 arena_bytes=mem[-1]['arena'],model_flash_bytes=info['bytes'],partition_bytes=mem[-1]['partition'],
                 loaded_memory=loaded['memory'],latencies_ms=latencies,predictions=pred)
        report['models'][name]=row
        (a.out/'benchmark_esp32.json').write_text(json.dumps(report,indent=2))
        print(name,row['median_ms'],'ms',matches,'/',a.windows,flush=True)
    print(a.out/'benchmark_esp32.json')

if __name__=='__main__':main()
