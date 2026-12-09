"""Part A: emulate an ESP over TCP and download each labelled capture."""
import csv
import io
import json
import os
from pathlib import Path
import socket
import tempfile
import unittest
import zlib
from urllib.request import Request, urlopen

from imu_gui import start_gui
from imu_protocol import TCPFrames, FIELDS, HEADER, RECORD, decode_packet, encode_control, tcp_frame
from imu_server import IMUServer
from imu_settings import DEFAULTS, encode_config
from test_imu_server import free_port, read_frame
from capture_test_utils import sample_block, packets_for


class PartATests(unittest.TestCase):
    def test_all_activities_tcp_to_automatic_csv(self):
        identity = 10, 20
        groups = [packets_for(sample_block(window)) for window in range(10)]
        for activity in ('Caminar', 'Trotar', 'Correr', 'Saltar', 'Quieto'):
            with self.subTest(activity=activity), tempfile.TemporaryDirectory() as folder:
                server = IMUServer('127.0.0.1', free_port(), free_port(), folder)
                server.start()
                self.assertEqual(len(server.sockets), 2)
                self.assertTrue(all(s.type == socket.SOCK_STREAM for s in server.sockets))
                gui = start_gui(server, '127.0.0.1', 0)
                base = f'http://127.0.0.1:{gui.server_port}'
                def post(action, body=None):
                    data = json.dumps(body).encode() if body else b''
                    with urlopen(Request(base + '/api/' + action, data=data,
                                         headers={'X-TIC3-Control': '1'}), timeout=3) as r:
                        return json.load(r)
                def exchange(sock, kind, revision=0, state=255, payload=b''):
                    sock.sendall(tcp_frame(encode_control(kind, *identity, revision, state, payload=payload)))
                    return decode_packet(read_frame(sock))[0]
                try:
                    with socket.create_connection(('127.0.0.1', server.control_port), timeout=3) as control:
                        exchange(control, 1)
                        exchange(control, 10, payload=encode_config(DEFAULTS))
                        exchange(control, 7, state=0)
                        session = post('start', {'sujeto': 'S01', 'label': activity})['peers'][0]['session']
                        exchange(control, 7, 1, 1)
                        with socket.create_connection(('127.0.0.1', server.port), timeout=3) as data:
                            exchange(data, 1)
                            for packets in groups:
                                for _ in range(2):  # Replay must not duplicate samples.
                                    for packet in packets:
                                        frame = tcp_frame(packet)
                                        data.sendall(frame[:3])
                                        data.sendall(frame[3:])
                                    self.assertEqual(decode_packet(read_frame(data))[0]['type'], 3)
                        exchange(control, 7, 1, 6)
                        with urlopen(base + '/api/dataset/' + session['id'], timeout=3) as r:
                            reader = csv.DictReader(io.StringIO(r.read().decode()))
                            self.assertEqual(reader.fieldnames, ['timestamp', 'sujeto', 'ax', 'ay', 'az', 'label'])
                            rows = list(reader)
                        self.assertEqual(len(rows), 4000)
                        self.assertEqual({r['label'] for r in rows}, {activity})
                        self.assertEqual({r['sujeto'] for r in rows}, {'S01'})
                        self.assertEqual(rows[0]['timestamp'], '0')
                        self.assertEqual(rows[1]['timestamp'], '5')
                        saved = server.control.snapshot()['peers'][0]['session']
                        self.assertTrue(Path(saved['training_csv']).is_file())
                        self.assertEqual(saved['result'], 'target_reached_and_saved')
                finally:
                    gui.shutdown()
                    gui.server_close()
                    server.close()


if __name__ == '__main__':
    unittest.main()
