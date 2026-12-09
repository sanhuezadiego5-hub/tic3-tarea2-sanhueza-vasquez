import json
import tempfile
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from imu_server import IMUServer
from imu_gui import start_gui
from imu_settings import DEFAULTS


class ControlTests(unittest.TestCase):
    def test_gui_has_no_configuration_api_or_controls_and_rejects_legacy_start(self):
        with tempfile.TemporaryDirectory() as folder:
            server=IMUServer(folder=folder)
            peer=server.control.register((10,20),('127.0.0.1',1))
            peer.update(reported=0,confirmed_command=0,effective_config=dict(DEFAULTS,interval_ms=1000))
            gui=start_gui(server,'127.0.0.1',0);base=f'http://127.0.0.1:{gui.server_port}'
            def post(action,data):
                return urlopen(Request(base+'/api/'+action,data=json.dumps(data).encode(),headers={'X-TIC3-Control':'1'}))
            try:
                with urlopen(base) as r:page=r.read().decode()
                for text in ('id="settings"','id="apply"','id="interval_ms"','id="accel_hz"','gyro','angular_velocity'):
                    self.assertNotIn(text,page)
                with self.assertRaises(HTTPError) as error:post('config',DEFAULTS)
                self.assertEqual(error.exception.code,404);error.exception.close()
                with self.assertRaises(HTTPError) as error:post('start',dict(sujeto='S01',label='Caminar'))
                self.assertEqual(error.exception.code,409);error.exception.close()
                peer['effective_config']=dict(DEFAULTS)
                with post('start',dict(sujeto='S01',label='Caminar')) as r:started=json.load(r)
                self.assertTrue(started['peers'][0]['desired'])
                restarted=IMUServer(folder=folder)
                path=restarted.control.sessions/(peer['session']['id']+'.json')
                self.assertEqual(json.loads(path.read_text())['result'],'interrupted_unconfirmed')
            finally:gui.shutdown();gui.server_close()


    def test_old_completion_cannot_finish_a_new_capture(self):
        with tempfile.TemporaryDirectory() as folder:
            server=IMUServer(folder=folder)
            p=server.control.register((10,20),('127.0.0.1',1))
            p.update(reported=6,confirmed_command=0,effective_config=dict(DEFAULTS))
            server.control.command('start',dict(sujeto='S01',label='Quieto'))
            reply=server.control.report((10,20),('127.0.0.1',1),0,6)
            self.assertEqual(reply,(5,1,255))
            self.assertTrue(p['desired'])
            self.assertNotIn('ended_utc',p['session'])
            self.assertNotIn('automatic_stop',p['session'])
