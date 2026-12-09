import socket
import tempfile
import unittest
from imu_protocol import TCPFrames, decode_packet, encode_control, tcp_frame
from imu_server import IMUServer
from capture_test_utils import sample_block, packets_for


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        return sock.getsockname()[1]


def read_frame(sock):
    decoder=TCPFrames()
    while True:
        data=sock.recv(4096)
        if not data:raise ConnectionError('unexpected EOF')
        frames=decoder.feed(data)
        if frames:return frames[0]


class IMUServerTests(unittest.TestCase):
    def test_ack_after_durable_save_and_replay_after_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            port,control=free_port(),free_port()
            for repeat in range(2):
                server=IMUServer('127.0.0.1',port,control,folder);server.start()
                try:
                    with socket.create_connection(('127.0.0.1',port),timeout=3) as client:
                        client.sendall(tcp_frame(encode_control(1,10,20)))
                        self.assertEqual(decode_packet(read_frame(client))[0]['type'],4)
                        for p in packets_for(sample_block()):client.sendall(tcp_frame(p))
                        self.assertEqual(decode_packet(read_frame(client))[0]['type'],3)
                    self.assertEqual(len(list(server.store.folder.rglob('window-*.bin'))),1)
                    self.assertEqual(len(list(server.store.folder.rglob('window-*.csv'))),1)
                finally:server.close()
