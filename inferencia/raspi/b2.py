"""B2 control over existing CRC/framed TCP control socket; no GUI blocking IO."""
from collections import deque
import hashlib
import json
from pathlib import Path
import secrets
import struct
import threading
import time
MODELS = {"Naive_Bayes":"Naive Bayes","SVM_RBF":"SVM","Random_Forest":"Random Forest","CNN":"CNN sobre GAF","LSTM":"LSTM","Stacking":"CNN+LSTM"}

IDS = {i+1: name for i,name in enumerate(('Naive_Bayes','SVM_RBF','Random_Forest','CNN','LSTM','Stacking'))}
CLASSES = ['Caminar','Trotar','Correr','Saltar','Quieto']


class ESPController:
    def __init__(self, folder, control, log_folder):
        self.folder = Path(folder)
        self.control = control
        self.log_folder = Path(log_folder)
        self.log_folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.commands = deque()
        self.inflight = None
        self.next_seq = secrets.randbelow(0x7fffffff)+1
        self.identity = None
        self.last_seen = 0
        self.last_result = None
        self.preview_rows = deque(maxlen=400)
        self.preview_key = None
        self.preview_next = None
        self.preview_seen = 0
        self.state = dict(destination='raspberry', requested_destination='raspberry',
                          models=MODELS, active_model=None, requested_model=None,
                          loading=False, progress=0, result=None, error=None,
                          signal=[], dropped_windows=0, generation=0,
                          transport='B2 TCP control 5000', memory=None, busy=False)

    def _enqueue(self, op, **values):
        self.next_seq = (self.next_seq+1)&0xffffffff or 1
        self.commands.append(dict(op=op, seq=self.next_seq, **values))

    def _prepare(self):
        if time.monotonic()-self.last_seen>4:
            raise ValueError('ESP sin firmware B2 conectado')
        if self.commands or self.inflight:
            raise ValueError('Esperar a que termine la operación B2')
        self.control.command('stop')
        self.state.update(result=None, signal=[], error=None, generation=self.state['generation']+1)
        self.preview_rows.clear()
        self.preview_key = self.preview_next = None

    def select_destination(self, destination):
        if destination not in ('raspberry','esp32'):
            raise ValueError('Destino desconocido')
        with self.lock:
            self._prepare()
            self.state['requested_destination'] = destination
            self._enqueue('mode', destination=destination)

    def select(self, name):
        if name not in MODELS:
            raise ValueError('Modelo desconocido')
        manifest = json.loads((self.folder/'manifest.json').read_text())
        info = manifest['models'][name]
        blob = (self.folder/(name+'.bin')).read_bytes()
        if len(blob)!=info['bytes'] or hashlib.sha256(blob).hexdigest()!=info['sha256']:
            raise ValueError('Paquete B2 corrupto')
        with self.lock:
            self._prepare()
            if self.state['destination']!='esp32':
                raise ValueError('Seleccionar destino ESP32 primero')
            self.state.update(requested_model=name, loading=True, progress=0, active_model=None)
            self._enqueue('begin', size=len(blob), sha256=info['sha256'])
            for offset in range(0,len(blob),384):
                self._enqueue('chunk', offset=offset, hex=blob[offset:offset+384].hex())
            self._enqueue('commit')

    def test(self, window_hex):
        blob = bytes.fromhex(window_hex)
        if len(blob)!=4800 or not all(__import__('math').isfinite(v[0]) for v in struct.iter_unpack('<f',blob)):
            raise ValueError('Test requiere 400×3 float32 finitos')
        with self.lock:
            if not self.state['active_model']:
                raise ValueError('Cargar modelo antes del test')
            self._prepare()
            self._enqueue('test_begin')
            for offset in range(0,len(blob),384):
                self._enqueue('test_chunk', offset=offset, hex=blob[offset:offset+384].hex())
            self._enqueue('test_run')

    def _preview(self, identity, telemetry):
        text = telemetry.get('preview', '')
        if not isinstance(text,str) or len(text)>240 or len(text)%12:
            raise ValueError('Previsualización XYZ inválida')
        first, generation = telemetry.get('preview_first',0), telemetry.get('preview_gen',0)
        if type(first) is not int or type(generation) is not int or min(first,generation)<0:
            raise ValueError('Secuencia de previsualización inválida')
        key = (identity,generation,telemetry['destination'])
        raw = bytes.fromhex(text)
        if key!=self.preview_key or (raw and self.preview_next is not None and first!=self.preview_next):
            self.preview_rows.clear()
            self.preview_next = None
        self.preview_key = key
        if raw and telemetry['destination']=='esp32':
            self.preview_rows.extend([x/4096.0 for x in xyz] for xyz in struct.iter_unpack('!hhh',raw))
            self.preview_next = first+len(raw)//6
            self.preview_seen = time.monotonic()
        self.state['signal'] = list(self.preview_rows)

    def report(self, identity, telemetry, acquisition_state):
        with self.lock:
            if telemetry.get('v') != 1:
                raise ValueError('Versión B2 desconocida')
            if self.identity is not None and identity!=self.identity:
                self.commands.clear();self.inflight=None
                self.state.update(loading=False,result=None,error='ESP reiniciada: recargar si transferencia incompleta')
                self.last_result=None
            self.identity=identity;self.last_seen=time.monotonic()
            self._preview(identity,telemetry)
            if self.inflight and telemetry['ack']==self.inflight['seq']:
                if telemetry.get('error'):
                    self.commands.clear()
                    self.state.update(error=telemetry['error'], loading=False)
                elif self.inflight['op']=='commit':
                    expected=self.state['requested_model']
                    if IDS.get(telemetry['id'])!=expected:
                        self.state['error']='ESP confirmó un modelo diferente'
                    self.state['loading']=False
                self.inflight=None
            self.state.update(destination=telemetry['destination'], busy=telemetry['busy'],
                              device_id=identity[0], boot_id=identity[1],
                              dropped_windows=telemetry.get('missed_windows',0),
                              progress=telemetry['received']/max(1,telemetry['total']),
                              memory=telemetry)
            if not self.state['loading']:
                self.state['active_model']=IDS.get(telemetry['id'])
            key=(identity,telemetry['seq'],telemetry['generation'])
            if not telemetry['valid']:
                self.state['result']=None
            elif key!=self.last_result:
                name=IDS.get(telemetry['id']);c=telemetry['class']
                if name is None or type(c) is not int or not 0<=c<5:
                    raise ValueError('Resultado B2 inválido')
                self.last_result=key
                result=dict(model=name, protocol='sujeto', class_id=c, activity=CLASSES[c],
                            confidence=None if name=='SVM_RBF' or telemetry.get('quiet_gate',False) else telemetry['value'],
                            decision_score=telemetry['value'] if name=='SVM_RBF' else None,
                            quiet_gate=bool(telemetry.get('quiet_gate',False)),
                            inference_ms=telemetry['ms'],source='dataset_replay_on_esp32' if telemetry['test'] else 'bmi270',
                            result_seq=telemetry['seq'],out=telemetry.get('out'),memory=dict(telemetry),
                            received_monotonic=time.monotonic())
                self.state['result']=result
                with (self.log_folder/'esp32.jsonl').open('a') as f:
                    f.write(json.dumps(result,allow_nan=False)+'\n')
            if self.inflight is None and self.commands and not telemetry['busy'] and acquisition_state in (0,6):
                self.inflight=self.commands.popleft()
            return self.inflight

    def snapshot(self):
        with self.lock:
            state=dict(self.state)
            age=time.monotonic()-self.last_seen
            result=state.get('result')
            # Keep the last prediction visible while the ESP is legitimately
            # computing a long DL window. Heartbeat age still detects a lost ESP.
            working=bool(state.get('busy') or (state.get('memory') or {}).get('busy'))
            state['stale']=age>3 or not result or (time.monotonic()-result['received_monotonic']>3 and not working)
            state['online']=age<4
            if age>3 or time.monotonic()-self.preview_seen>3:
                state['signal']=[]
            state['pending_commands']=len(self.commands)+(self.inflight is not None)
            return state
