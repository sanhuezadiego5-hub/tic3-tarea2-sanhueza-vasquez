"""Receiver for TIC3 IMU v1: TCP only, durable blocks, idempotent ACK."""
import argparse
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time

from imu_control import CaptureControl
from imu_settings import decode_config, encode_config, validate_capture_block, validate_inference_block, B1_CONFIG
from imu_protocol import Reassembler, TCPFrames, decode_packet, encode_control, tcp_frame
from imu_storage import encode_block, encode_csv, fingerprint, load_block, training_csv_chunks, training_relative_path

LOG = logging.getLogger("imu_server")


class BlockStore:
    def __init__(self, folder, training_folder=None):
        self.folder = Path(folder)
        self.training_folder = Path(training_folder) if training_folder is not None else self.folder / "muestras_entrenamiento"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.started = time.time()
        self.blocks = self.duplicates = self.lost = self.errors = 0
        self.samples = {"acceleration": 0}
        self.control = None

    @staticmethod
    def atomic_json(path, value):
        BlockStore.atomic_bytes(path, json.dumps(value, separators=(",", ":"), allow_nan=False).encode())

    @staticmethod
    def atomic_bytes(path, value):
        temporary = None
        try:
            with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False) as file:
                temporary = file.name
                if isinstance(value, bytes):
                    file.write(value)
                else:
                    file.writelines(value)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, path)
            temporary = None
            fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            if temporary is not None:
                os.unlink(temporary)

    def save(self, block, transport, encoding):
        validate_capture_block(block)
        if transport != 'tcp' or encoding != 'binary':
            raise ValueError('Solo TCP binario; CSV adicional automático')
        stream = "acceleration"
        digest = fingerprint(block)
        base = self.folder / f'{block["device_id"]:016x}_{block["boot_id"]:016x}' / stream
        with self.lock:
            base.mkdir(parents=True, exist_ok=True)
            stem = base / f'window-{block["window_seq"]:010d}'
            path = stem.with_suffix('.bin' if encoding == 'binary' else '.json')
            for existing in (stem.with_suffix('.bin'), stem.with_suffix('.json')):
                if existing.exists():
                    previous = load_block(existing)
                    if fingerprint(previous) != digest:
                        raise ValueError("conflicting replay of saved block")
                    # Repair a missing CSV before acknowledging a replay.
                    if not stem.with_suffix('.csv').exists():
                        self.atomic_bytes(stem.with_suffix('.csv'), encode_csv(previous))
                    self.duplicates += 1
                    self.update_status()
                    return existing, False
            data = {k: v for k, v in block.items() if k != '_raw_records'}
            data.update(sha256=digest, transport=transport, encoding=encoding,
                        mode="sequential" if block["flags"] & 8 else "parallel", timestamp_kind="nominal_sample_sequence",
                        received_utc=datetime.now(timezone.utc).isoformat(), stream_name=stream,
                        si_unit="m/s2",
                        scale_to_si=block["range"] * 9.80665 / 32768)
            data["session_id"] = self.control.session_id((block["device_id"], block["boot_id"]),block["window_seq"]) if self.control else None
            if data['session_id']:
                manifest=self.control.sessions / (data['session_id']+'.json')
                session = json.loads(manifest.read_text())
                data['configuration'] = session.get('configuration')
                data.update(sujeto=session.get('sujeto', 'sin_sujeto'),
                            label=session.get('label', 'sin_etiquetar'))
            duration = (block["window_end_us"] - block["window_start_us"]) / 1e6
            data["captured_samples_per_second"] = block["sample_count"] / duration if duration > 0 else None
            # Persist CSV before the canonical block: ACK implies both are durable.
            self.atomic_bytes(stem.with_suffix('.csv'),
                              encode_csv(dict(data, _raw_records=block.get('_raw_records'))))
            if encoding == 'binary':
                self.atomic_bytes(path, encode_block(dict(data, _raw_records=block.get('_raw_records'))))
            else:
                self.atomic_json(path, data)
            self.blocks += 1
            self.samples[stream] += block["sample_count"]
            self.update_status()
            if self.control:
                self.control.saved(data, path)
            return path, True

    def export_training_session(self, session):
        """Publish one complete, atomic accelerometer CSV from durable blocks."""
        if not session.get('sujeto') or not session.get('label'):
            return  # Historical/unlabelled captures have no invented training labels.
        if not session.get('samples', {}).get('acceleration'):
            session.update(validation_status='failed', validation_error='Sin ventanas completas de 400 muestras')
            return
        base = self.folder / f"{session['device']}_{session['boot']}" / 'acceleration'
        paths = sorted([*base.glob('window-*.bin'), *base.glob('window-*.json')],
                       key=lambda p: p.stem)

        def blocks():
            seen = set()
            for path in paths:
                if path.stem in seen:
                    continue
                block = load_block(path)
                if block.get('session_id') == session['id']:
                    seen.add(path.stem)
                    yield block

        output = self.training_folder / training_relative_path(session)
        output.parent.mkdir(parents=True, exist_ok=True)
        self.atomic_bytes(output, training_csv_chunks(blocks(), session['sujeto'], session['label']))
        session['training_csv'] = str(output.resolve())
        session['training_filename'] = output.name
        session['training_relative_path'] = output.relative_to(self.training_folder).as_posix()
        session['training_csv_unit'] = 'g'
        session['training_timestamp_kind'] = 'nominal_sample_sequence_ms'

    def update_status(self):
        with self.lock:
            self.atomic_json(self.folder / "status.json", {
                "started_utc": datetime.fromtimestamp(self.started, timezone.utc).isoformat(),
                "uptime_s": round(time.time() - self.started, 3), "unique_blocks_this_run": self.blocks,
                "duplicate_blocks_this_run": self.duplicates, "samples_this_run": self.samples,
                "expired_blocks_this_run": self.lost, "errors_this_run": self.errors,
                "updated_utc": datetime.now(timezone.utc).isoformat(),
            })

    def expire(self, assembler):
        expired = assembler.expire()
        if expired:
            with self.lock:
                self.lost += len(expired)
                self.update_status()
            for key, missing in expired:
                LOG.warning("Incomplete block %s missing=%s", key, missing)


class IMUServer:
    def __init__(self, host="0.0.0.0", port=5001, control_port=5000, folder="sensores", max_clients=8, training_folder=None, models=None, inference_log=None, b2_models=None):
        self.host, self.port, self.control_port = host, port, control_port
        self.store = BlockStore(folder, training_folder)
        self.inference = None
        if models:
            from b1.manager import InferenceManager
            self.inference = InferenceManager(models, inference_log or Path(folder).parent / 'b1_evidencias')
        self.control = CaptureControl(self.store, allow_inference=bool(models))
        from b2 import ESPController
        self.b2 = ESPController(b2_models or Path(__file__).resolve().parents[1]/"esp32/b2/paquetes", self.control, Path(inference_log or Path(folder).parent/"b1_evidencias")/"b2")
        self.store.control = self.control
        self.slots = threading.BoundedSemaphore(max_clients)
        self.stop = threading.Event()
        self.sockets = []
        self.threads = []

    def start(self):
        try:
            for sock_type, port, role in ((socket.SOCK_STREAM, self.port, "data"),
                                          (socket.SOCK_STREAM, self.control_port, "control")):
                sock = socket.socket(socket.AF_INET, sock_type)
                self.sockets.append(sock)
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind((self.host, port))
                sock.settimeout(0.5)
                if sock_type == socket.SOCK_STREAM:
                    sock.listen(8)
                target = self.accept_loop
                thread = threading.Thread(target=target, args=(sock, role), daemon=True)
                self.threads.append(thread)
            for thread in self.threads:
                thread.start()
            self.store.update_status()
            LOG.info("Listening TCP=%s:%s control TCP=%s; store=%s", self.host, self.port,
                     self.control_port, self.store.folder.resolve())
        except Exception:
            self.close()
            raise

    def close(self):
        self.stop.set()
        for sock in self.sockets:
            sock.close()
        for thread in self.threads:
            thread.join(timeout=1)
        if self.inference:
            self.inference.close()

    def accept_loop(self, listener, role):
        while not self.stop.is_set():
            try:
                conn, addr = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            if not self.slots.acquire(blocking=False):
                conn.close()
                continue
            threading.Thread(target=self.tcp_client, args=(conn, addr, role), daemon=True).start()

    def tcp_client(self, conn, addr, role):
        assembler, frames = Reassembler(timeout=2, keep_raw=True), TCPFrames()
        identity = None
        connected = last_data = time.monotonic()
        try:
            with conn:
                conn.settimeout(1)
                while not self.stop.is_set():
                    self.store.expire(assembler)
                    if identity is None and time.monotonic() - connected > 3:
                        raise TimeoutError("HELLO timeout")
                    if time.monotonic() - last_data > 180:
                        break
                    try:
                        chunk = conn.recv(4096)
                    except socket.timeout:
                        continue
                    if not chunk:
                        break
                    last_data = time.monotonic()
                    for packet in frames.feed(chunk):
                        header, payload = decode_packet(packet)
                        peer = header["device_id"], header["boot_id"]
                        if header["type"] == 1:
                            if identity is not None and identity != peer:
                                raise ValueError("identity changed within TCP connection")
                            identity = peer
                            if role == "control":
                                self.control.register(identity, addr)
                            conn.sendall(tcp_frame(encode_control(4, *identity)))
                            LOG.info("HELLO %s device=%016x boot=%016x role=%s", addr, *identity, role)
                        elif header["type"] == 20 and role == "control":
                            if identity != peer:
                                raise ValueError("B2 without matching HELLO")
                            telemetry=json.loads(payload)
                            kind,seq,state=self.control.report(identity,addr,header['window_seq'],header['stream'])
                            command=self.b2.report(identity,telemetry,header['stream'])
                            if command is not None:
                                conn.sendall(tcp_frame(encode_control(21,*identity,command['seq'],255,payload=json.dumps(command,separators=(',',':')).encode())))
                            else:
                                extra=encode_config(self.control.peers[identity]['pending_config']) if kind==9 else b''
                                conn.sendall(tcp_frame(encode_control(kind,*identity,seq,state,payload=extra)))
                        elif header["type"] == 7 and role == "control":
                            if identity != peer:
                                raise ValueError("STATE without matching HELLO")
                            kind, seq, state = self.control.report(identity, addr, header['window_seq'], header['stream'], payload)
                            extra=encode_config(self.control.peers[identity]['pending_config']) if kind==9 else b''
                            conn.sendall(tcp_frame(encode_control(kind, *identity, seq, state, payload=extra)))
                        elif header['type'] in (10,11) and role=='control':
                            if identity!=peer:raise ValueError('CONFIG result without HELLO')
                            try:
                                config=decode_config(payload, allow_inference=self.inference is not None) if header['type']==10 else None
                            except ValueError as error:
                                with self.control.lock:
                                    legacy=self.control.register(identity, addr)
                                    legacy.update(effective_config=None, config_error=str(error), last_seen=time.monotonic())
                                conn.sendall(tcp_frame(encode_control(8,*identity,header['window_seq'],255)))
                                continue
                            kind,seq,state=self.control.configuration_result(identity,addr,header['window_seq'],config,
                                0 if header['type']==10 else header['stream'])
                            extra=encode_config(self.control.peers[identity]['pending_config']) if kind==9 else b''
                            conn.sendall(tcp_frame(encode_control(kind,*identity,seq,state,payload=extra)))
                        elif header["type"] == 2 and role == "data":
                            if identity != peer:
                                raise ValueError("DATA received without matching HELLO")
                            block = assembler.push(packet)
                            if block is None:
                                continue
                            if self.inference and block['sample_count'] == 200:
                                validate_inference_block(block)
                                with self.control.lock:
                                    p = self.control.peers.get(identity)
                                    if not p or p['effective_config'] != B1_CONFIG or not p['desired']:
                                        raise ValueError('DATA B1 fuera de una sesión de inferencia activa')
                                    stream_identity = (*identity, p['command'])
                                if not block['duplicate']:
                                    self.inference.ingest(block, stream_identity)
                                # B1 no crea dataset: ACK significa recepción validada, no persistencia.
                                conn.sendall(tcp_frame(encode_control(3, *identity, block['window_seq'], block['stream'])))
                                continue
                            path, created = self.store.save(block, "tcp", "json" if packet.startswith(b"{") else "binary")
                            conn.sendall(tcp_frame(encode_control(3, *identity, block["window_seq"], block["stream"])))
                            if created:
                                if self.inference:
                                    self.inference.ingest(block, identity)
                                LOG.info("Saved %s n=%d fs=%dHz drops=%d fifo_skip=%d", path,
                                         block["sample_count"], block["sample_hz"], block["output_dropped_blocks"],
                                         block["fifo_skipped_frames"])
                        else:
                            raise ValueError("unexpected message type/channel")
        except (OSError, ValueError, TimeoutError) as error:
            LOG.warning("Client %s closed: %s", addr, error)
            with self.store.lock:
                self.store.errors += 1
                self.store.update_status()
        finally:
            if role == 'data' and self.inference:
                self.inference.reset()
            self.slots.release()


def main():
    # Permite al servicio existente (User=raccoon) activar su entorno B1
    # mediante un archivo del proyecto, sin modificar unidades del sistema.
    runtime_path=Path(__file__).with_name('b1-runtime.json')
    runtime=json.loads(runtime_path.read_text()) if runtime_path.is_file() else {}
    python=runtime.get('python')
    if python and os.path.abspath(sys.executable) != os.path.abspath(python):
        os.execv(python,[python,str(Path(__file__).resolve()),*sys.argv[1:]])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=5001)
    parser.add_argument("--control-port", type=int, default=5000)
    parser.add_argument("--output", default="sensores")
    parser.add_argument("--training-output", default=str(Path(__file__).resolve().parents[1] / "muestras_entrenamiento"),
                        help="Carpeta de CSV organizados por sujeto y actividad")
    parser.add_argument("--gui-port", type=int, default=8080, help="0 desactiva GUI")
    parser.add_argument('--models', default=runtime.get('models', str(Path(__file__).resolve().parent/'modelos/completo_sujeto')), help='Paquete versionado de los seis modelos B1')
    parser.add_argument('--inference-log', default=runtime.get('inference_log'), help='Directorio de métricas B1')
    parser.add_argument('--b2-models',default=runtime.get('b2_models'),help='Paquetes binarios B2')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    server = IMUServer(args.host, args.port, args.control_port, args.output, training_folder=args.training_output,
                       models=args.models, inference_log=args.inference_log, b2_models=args.b2_models)
    gui = None
    try:
        server.start()
        if args.gui_port:
            from imu_gui import start_gui
            gui = start_gui(server, args.host, args.gui_port)
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        if gui:
            gui.shutdown()
            gui.server_close()
        server.close()


if __name__ == "__main__":
    main()
