"""RF8: fronteras, continuidad y transporte TCP, sin hardware ni dataset real."""
import socket
import tempfile
import unittest
from b1.buffer import WindowBuffer
from capture_test_utils import sample_block, packets_for
from imu_protocol import decode_packet, encode_control, tcp_frame
from imu_server import IMUServer
from imu_settings import (B1_CONFIG, B1_CONTRACT, CONFIG, decode_config,
                          validate_config, validate_inference_block, validate_capture_block)
from test_imu_server import free_port, read_frame


def b1_block(index):
    block=sample_block(index)
    start=1000000+index*1000000
    block.update(sample_count=200, interval_ms=1000, window_start_us=start,
                 window_end_us=start+1000000, sample_seq=[index*200+i for i in range(200)],
                 read_us=[start+i*5000 for i in range(200)],values=[0,4096,0]*200)
    return block


class FakeInference:
    def __init__(self):
        self.buffer=WindowBuffer()
        self.ready=[]

    def ingest(self,block,identity):
        for i,sequence in enumerate(block['sample_seq']):
            ready=self.buffer.push(identity,sequence,block['values'][i*3:i*3+3])
            if ready:self.ready.append(ready)

    def reset(self):
        self.buffer.reset()

    def close(self):
        pass


class B1Tests(unittest.TestCase):
    def test_exact_overlap_and_warmup(self):
        ring=WindowBuffer()
        results=[]
        for i in range(1000):
            ready=ring.push('session',i,(i,i,i))
            if ready:results.append(ready)
        self.assertEqual([seq for seq,_ in results],[399,599,799,999])
        self.assertEqual(results[0][1][200:],results[1][1][:200])
        self.assertEqual(results[-1][1][0],(600,600,600))

    def test_gap_identity_and_sequence_wrap(self):
        ring=WindowBuffer()
        for i in range(399):self.assertIsNone(ring.push('a',i,(0,0,0)))
        self.assertIsNone(ring.push('a',400,(1,1,1)))
        self.assertEqual(len(ring.rows),1)
        self.assertIsNone(ring.push('b',401,(2,2,2)))
        self.assertEqual(len(ring.rows),1)
        ring.reset()
        for i in range(400):
            result=ring.push('a',(0xffffff00+i)&0xffffffff,(0,0,0))
        self.assertIsNotNone(result)

    def test_contract_separates_acquisition_from_inference(self):
        payload=CONFIG.pack(200,0,8,0,1000,0,0,1,0,0,2,B1_CONTRACT)
        self.assertEqual(decode_config(payload,allow_inference=True),B1_CONFIG)
        with self.assertRaises(ValueError):decode_config(payload)
        with self.assertRaises(ValueError):validate_config(B1_CONFIG)
        block=b1_block(0)
        validate_inference_block(block)
        with self.assertRaises(ValueError):validate_capture_block(block)
        for key in ['fifo_errors','i2c_errors','output_dropped_blocks']:
            with self.assertRaises(ValueError):validate_inference_block(dict(block,**{key:1}))
        block['sample_seq'][5]+=1
        with self.assertRaises(ValueError):validate_inference_block(block)

    def test_tcp_b1_deduplicates_and_never_writes_training_data(self):
        with tempfile.TemporaryDirectory() as folder:
            server=IMUServer('127.0.0.1',free_port(),free_port(),folder)
            server.inference=FakeInference()
            server.control.allow_inference=True
            peer=server.control.register((10,20),('127.0.0.1',0))
            peer.update(effective_config=B1_CONFIG,reported=0,confirmed_command=0)
            server.control.command('inference_start')
            server.start()
            try:
                with socket.create_connection(('127.0.0.1',server.port),timeout=3) as client:
                    client.sendall(tcp_frame(encode_control(1,10,20)))
                    self.assertEqual(decode_packet(read_frame(client))[0]['type'],4)
                    for index in [0,0,1,2,3]:
                        for packet in packets_for(b1_block(index)):
                            client.sendall(tcp_frame(packet))
                        self.assertEqual(decode_packet(read_frame(client))[0]['type'],3)
                    self.assertEqual([seq for seq,_ in server.inference.ready],[399,599,799])
                    self.assertEqual(server.store.blocks,0)
                    self.assertFalse(list(server.store.folder.rglob('window-*.csv')))
            finally:
                server.close()


if __name__=='__main__':
    unittest.main()
