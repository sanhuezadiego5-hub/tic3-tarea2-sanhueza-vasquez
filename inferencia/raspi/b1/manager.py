"""Coordinador liviano: recepción nunca espera al modelo o a su carga."""
from collections import deque
from datetime import datetime, timezone
import json
import multiprocessing as mp
from pathlib import Path
import queue
import threading
import time
from .buffer import WindowBuffer
from .engine import MODELS, worker


class InferenceManager:
    def __init__(self, folder, log_folder):
        self.folder = str(Path(folder).resolve())
        self.log_folder = Path(log_folder)
        self.log_folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.buffer = WindowBuffer()
        self.pending = deque(maxlen=2)
        self.commands = queue.Queue(maxsize=1)
        self.stop_event = threading.Event()
        self.state = dict(models=MODELS, active_model=None, requested_model=None,
                          loading=False, result=None, error=None, dropped_windows=0,
                          signal=[], generation=0, transport=None, last_sample_at=None)
        self.stream_generation = 0
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def select(self, name):
        if name not in MODELS:
            raise ValueError('Modelo desconocido')
        with self.lock:
            self.state.update(requested_model=name, active_model=None, loading=True,
                              result=None, error=None, generation=self.state['generation']+1)
            self.pending.clear()
            try:
                self.commands.get_nowait()
            except queue.Empty:
                pass
            self.commands.put_nowait((name, self.state['generation']))

    def ingest(self, block, identity):
        scale = block['range'] / 32768
        with self.lock:
            self.state['transport'] = ('B1: 200 muestras por segundo' if block['sample_count'] == 200
                                       else 'Legado: ráfagas de 400 cada 2 s; RF8 no garantizado')
            self.state['last_sample_at'] = time.monotonic()
            for i, sequence in enumerate(block['sample_seq']):
                if self.buffer.identity != identity or (self.buffer.expected is not None and sequence != self.buffer.expected):
                    self.stream_generation += 1
                    self.pending.clear()
                    self.state['result'] = None
                xyz = [v * scale for v in block['values'][3*i:3*i+3]]
                ready = self.buffer.push(identity, sequence, xyz)
                if ready is not None:
                    final, window = ready
                    if self.state['active_model'] is not None:
                        if len(self.pending) == self.pending.maxlen:
                            self.state['dropped_windows'] += 1
                        self.pending.append(dict(window=window, final_sequence=final,
                                                 stream_generation=self.stream_generation,
                                                 sample_time_ms=block['read_us'][i]/1000,
                                                 received_monotonic=time.monotonic()))
            self.state['signal'] = list(self.buffer.rows)

    def reset(self):
        with self.lock:
            self.buffer.reset()
            self.stream_generation += 1
            self.pending.clear()
            self.state.update(signal=[], result=None, last_sample_at=None)

    def snapshot(self):
        with self.lock:
            result = dict(self.state)
            last = result.pop('last_sample_at')
            result['sample_age_s'] = None if last is None else time.monotonic()-last
            result['stale'] = last is None or result['sample_age_s'] > 3
            return result

    def _record(self, result):
        record = dict(utc=datetime.now(timezone.utc).isoformat(), **result)
        with (self.log_folder / 'inferencia.jsonl').open('a') as file:
            file.write(json.dumps(record, allow_nan=False) + '\n')

    def _run(self):
        process = connection = None
        generation = None
        busy = False
        deadline = 0

        def terminate():
            nonlocal process, connection
            if connection:
                connection.close()
            if process:
                if process.is_alive():
                    process.terminate()
                process.join(timeout=2)
                if process.is_alive():
                    process.kill()
                    process.join(timeout=2)
            process = connection = None

        try:
            while not self.stop_event.wait(.02):
                try:
                    name, generation = self.commands.get_nowait()
                except queue.Empty:
                    name = None
                if name is not None:
                    terminate()
                    context = mp.get_context('spawn')
                    connection, child = context.Pipe()
                    process = context.Process(target=worker, args=(child, self.folder, name), daemon=True)
                    process.start()
                    child.close()
                    busy, deadline = True, time.monotonic()+120
                if connection is None:
                    continue
                message = None
                try:
                    if connection.poll():
                        message = connection.recv()
                except (EOFError, OSError) as error:
                    message = dict(type='error', error=f'Worker desconectado: {error}')
                if message is None and (not process.is_alive() or (busy and time.monotonic() > deadline)):
                    message = dict(type='error', error='Worker detenido o tiempo máximo excedido')
                if message:
                    busy = False
                    with self.lock:
                        if generation == self.state['generation']:
                            if message['type'] == 'loaded':
                                self.state.update(active_model=message['model'], loading=False,
                                                  memory=message, error=None)
                            elif message['type'] == 'prediction':
                                message['delivery_age_ms'] = (time.monotonic()-message['received_monotonic'])*1000
                                if message['stream_generation'] == self.stream_generation:
                                    self.state['result'] = message
                            else:
                                self.state.update(active_model=None, loading=False, result=None, error=message['error'])
                    self._record(message)
                    if message['type'] == 'error':
                        terminate()
                        continue
                with self.lock:
                    if not busy and self.pending and generation == self.state['generation']:
                        request = self.pending.popleft()
                        connection.send(request)
                        busy, deadline = True, time.monotonic()+10
        finally:
            terminate()

    def close(self):
        self.stop_event.set()
        self.thread.join(timeout=5)
