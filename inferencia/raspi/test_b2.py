"""Protocol and transaction state regression, no dataset writes."""
import json
from pathlib import Path
import tempfile
import unittest
from b2 import ESPController
from imu_protocol import encode_control,decode_packet,tcp_frame,TCPFrames

class Control:
    def command(self,action):assert action=='stop'

class B2Tests(unittest.TestCase):
    def test_large_control_frame_and_crc(self):
        payload=json.dumps(dict(op='chunk',seq=123,offset=0,hex='ab'*384)).encode()
        packet=encode_control(21,1,2,123,payload=payload)
        stream=TCPFrames();wire=tcp_frame(packet);out=[]
        for i in range(0,len(wire),7):out+=stream.feed(wire[i:i+7])
        self.assertEqual(len(out),1);h,p=decode_packet(out[0]);self.assertEqual(p,payload)
        bad=bytearray(packet);bad[-1]^=1
        with self.assertRaises(ValueError):decode_packet(bad)

    def test_destination_only_after_device_ack_and_boot_change(self):
        with tempfile.TemporaryDirectory() as d:
            c=ESPController(d,Control(),d)
            t=dict(v=1,ack=0,destination='raspberry',busy=False,id=0,received=0,total=0,valid=False,seq=0,generation=0)
            self.assertIsNone(c.report((1,2),t,0))
            c.select_destination('esp32');self.assertEqual(c.snapshot()['destination'],'raspberry')
            cmd=c.report((1,2),t,0);self.assertEqual(cmd['op'],'mode')
            self.assertEqual(c.report((1,2),t,0),cmd)
            t.update(ack=cmd['seq'],destination='esp32')
            self.assertIsNone(c.report((1,2),t,0));self.assertEqual(c.snapshot()['destination'],'esp32')
            c.select_destination('raspberry');c.report((1,3),t,0)
            self.assertEqual(c.snapshot()['pending_commands'],0)
            self.assertIn('reiniciada',c.snapshot()['error'])

    def test_preview_scales_xyz_bounds_history_and_resets_on_gap(self):
        import struct
        with tempfile.TemporaryDirectory() as d:
            c=ESPController(d,Control(),d)
            t=dict(v=1,ack=0,destination='esp32',busy=False,id=1,received=0,total=0,valid=False,seq=0,generation=0,preview_gen=7)
            for batch in range(25):
                t.update(preview_first=batch*20,preview=(struct.pack('!hhh',4096,-8192,2048)*20).hex())
                c.report((1,2),t,1)
            state=c.snapshot()
            self.assertEqual(len(state['signal']),400)
            self.assertEqual(state['signal'][-1],[1.,-2.,.5])
            self.assertIsNone(state['result']) # This path never runs a Raspberry model.
            t.update(preview_first=600,preview=struct.pack('!hhh',-32768,32767,0).hex())
            c.report((1,2),t,1)
            self.assertEqual(c.snapshot()['signal'],[[-8.,32767/4096.,0.]])
            t.update(preview_gen=8,preview_first=0,preview='')
            c.report((1,2),t,0)
            self.assertEqual(c.snapshot()['signal'],[])

    def test_preview_rejects_malformed_and_expires_after_disconnect(self):
        import struct,time
        with tempfile.TemporaryDirectory() as d:
            c=ESPController(d,Control(),d)
            t=dict(v=1,ack=0,destination='esp32',busy=False,id=1,received=0,total=0,valid=False,seq=0,generation=0,preview_gen=0,preview_first=0,preview=struct.pack('!hhh',1,2,3).hex())
            c.report((1,2),t,1)
            self.assertEqual(len(c.snapshot()['signal']),1)
            c.preview_seen=time.monotonic()-4
            self.assertEqual(c.snapshot()['signal'],[])
            for text in ['zzzzzzzzzzzz','00','00'*126]:
                t['preview']=text
                with self.assertRaises(ValueError):c.report((1,2),t,1)

if __name__=='__main__':unittest.main()
