"""Local web GUI for IMU status, XYZ charts and confirmed START/STOP."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import re
from pathlib import Path
import threading
from imu_settings import FIXED_CAPTURE

PAGE = Path(__file__).with_name('imu_gui.html')


def start_gui(receiver, host='0.0.0.0', port=8080):
    def inference_snapshot():
        esp=receiver.b2.snapshot()
        state=esp if esp['destination']=='esp32' else receiver.inference.snapshot()
        return dict(state,destination=esp['destination'],requested_destination=esp['requested_destination'],esp32=esp)

    class Handler(BaseHTTPRequestHandler):
        def respond(self, value, code=200, content_type='application/json; charset=utf-8', filename=None):
            data = value if isinstance(value, bytes) else json.dumps(value, allow_nan=False).encode()
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            if filename:
                self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == '/':
                return self.respond(PAGE.read_bytes(), content_type='text/html; charset=utf-8')
            match = re.fullmatch(r'/api/dataset/([0-9a-f]{32})', self.path)
            if match:
                path = receiver.store.folder / 'datasets' / match[1] / 'datos_acelerometro.csv'
                manifest = receiver.control.sessions / (match[1] + '.json')
                if manifest.is_file():
                    session = json.loads(manifest.read_text())
                    candidate = Path(session.get('training_csv', str(path))).resolve()
                    if candidate.is_relative_to(receiver.store.training_folder.resolve()):
                        path = candidate
                if path.is_file():
                    return self.respond(path.read_bytes(), content_type='text/csv; charset=utf-8', filename=path.name)
                return self.respond({'error': 'CSV todavía no disponible'}, 404)
            if self.path == '/api/status':
                status = receiver.control.snapshot()
                status['fixed_capture'] = FIXED_CAPTURE
                with receiver.store.lock:
                    status['totals'] = dict(blocks=receiver.store.blocks, samples=dict(receiver.store.samples),
                        errors=receiver.store.errors, incomplete=receiver.store.lost)
                status['storage'] = str(receiver.store.folder.resolve())
                status['training_storage'] = str(receiver.store.training_folder.resolve())
                status['data_port'], status['control_port'] = receiver.port, receiver.control_port
                manifests = sorted(receiver.control.sessions.glob('*.json'), key=lambda p:p.stat().st_mtime, reverse=True)[:20]
                live={p['session']['id']:p['session'] for p in status['peers'] if p['session'] and p['online']}
                status['sessions'] = [live.get(p.stem) or json.loads(p.read_text()) for p in manifests]
                return self.respond(status)
            if self.path == '/api/inference':
                if receiver.inference is None:
                    return self.respond({'error': 'Inferencia no habilitada'}, 409)
                return self.respond(inference_snapshot())
            self.respond({'error': 'No encontrado'}, 404)

        def do_POST(self):
            # Local network only. Custom header + strict Origin prevents browser CSRF.
            origin = self.headers.get('Origin')
            if self.headers.get('X-TIC3-Control') != '1' or (origin and origin != 'http://' + self.headers.get('Host', '')):
                return self.respond({'error': 'Origen de control no permitido'}, 403)
            if self.path not in ('/api/start', '/api/stop', '/api/inference/model', '/api/inference/start', '/api/inference/destination', '/api/b2/test'):
                return self.respond({'error': 'No encontrado'}, 404)
            try:
                if self.headers.get('Transfer-Encoding'):
                    raise ValueError('Transfer-Encoding no admitido')
                length=int(self.headers.get('Content-Length','0'))
                if not 0<=length<=(12000 if self.path=='/api/b2/test' else 2048):
                    raise ValueError('Solicitud demasiado grande')
                if self.path=='/api/b2/test':
                    body=json.loads(self.rfile.read(length))
                    receiver.b2.test(body['hex'])
                    return self.respond(receiver.b2.snapshot())
                if self.path=='/api/inference/destination':
                    body=json.loads(self.rfile.read(length))
                    receiver.inference.reset()
                    receiver.b2.select_destination(body['destination'])
                    return self.respond(inference_snapshot())
                if self.path.startswith('/api/inference/'):
                    if receiver.inference is None:
                        raise ValueError('Inferencia no habilitada')
                    self.connection.settimeout(2)
                    if self.path.endswith('/model'):
                        body=json.loads(self.rfile.read(length))
                        if not isinstance(body,dict) or set(body)!={'model'}:
                            raise ValueError('Indicar solamente model')
                        if receiver.b2.snapshot()['destination']=='esp32':
                            receiver.b2.select(body['model'])
                        else:
                            receiver.inference.select(body['model'])
                    else:
                        if length:
                            raise ValueError('Inicio de inferencia no admite cuerpo')
                        esp=receiver.b2.snapshot()
                        if esp['pending_commands'] or esp['loading']:
                            raise ValueError('Esperar confirmación de carga/destino')
                        if esp['destination']=='esp32' and not esp['active_model']:
                            raise ValueError('Cargar modelo en ESP32 antes de iniciar')
                        receiver.inference.reset()
                        receiver.control.command('inference_start')
                    return self.respond(inference_snapshot())
                if self.path == '/api/start' and length:
                    self.connection.settimeout(2)
                    metadata = json.loads(self.rfile.read(length))
                    result = receiver.control.command('start', metadata)
                else:
                    if length:raise ValueError('Este comando no admite cuerpo')
                    result=receiver.control.command(self.path.rsplit('/', 1)[1])
                self.respond(result)
            except (ValueError, TimeoutError) as error:
                self.respond({'error': str(error)}, 409)

        def log_message(self, format, *args):
            if self.path != '/api/status':
                logging.getLogger('imu_gui').info(format, *args)

    gui = ThreadingHTTPServer((host, port), Handler)
    gui.daemon_threads = True
    threading.Thread(target=gui.serve_forever, daemon=True).start()
    logging.getLogger('imu_gui').info('GUI HTTP %s:%s', host, gui.server_port)
    return gui
