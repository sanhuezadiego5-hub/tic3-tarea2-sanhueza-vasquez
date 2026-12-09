"""Reproducción TCP aislada: cadencia de 1 Hz, cambio de modelo y GUI HTTP."""
import argparse
import json
from pathlib import Path
import socket
import tempfile
import time
import urllib.request
from capture_test_utils import packets_for
from test_b1 import b1_block
from test_imu_server import free_port, read_frame
from imu_gui import start_gui
from imu_protocol import decode_packet, encode_control, tcp_frame
from imu_server import IMUServer
from imu_settings import B1_CONFIG


def wait_until(predicate, timeout=30):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        result=predicate()
        if result:return result
        time.sleep(.03)
    raise TimeoutError('Condición de prueba no alcanzada')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models',required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='tic3-b1-replay-') as folder:
        server=IMUServer('127.0.0.1',free_port(),free_port(),folder,models=args.models,inference_log=args.out)
        server.start()
        gui=start_gui(server,'127.0.0.1',0)
        base=f'http://127.0.0.1:{gui.server_port}'
        def get():
            with urllib.request.urlopen(base+'/api/inference',timeout=1) as response:
                return json.load(response)
        def post(path,body=None):
            request=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else b'',
                        headers={'X-TIC3-Control':'1','Content-Type':'application/json'},method='POST')
            with urllib.request.urlopen(request,timeout=1) as response:
                return json.load(response)
        try:
            load_responses=[]
            for model in ['LSTM','CNN','Naive_Bayes']:
                start=time.monotonic()
                post('/api/inference/model',{'model':model})
                load_responses.append((time.monotonic()-start)*1000)
                assert get()['result'] is None
                wait_until(lambda:get()['active_model']==model)
            peer=server.control.register((10,20),('127.0.0.1',0))
            peer.update(effective_config=B1_CONFIG,reported=0,confirmed_command=0)
            post('/api/inference/start')
            with socket.create_connection(('127.0.0.1',server.port),timeout=3) as client:
                client.sendall(tcp_frame(encode_control(1,10,20)))
                assert decode_packet(read_frame(client))[0]['type']==4
                started=time.monotonic()
                arrivals=[]
                for index in range(5):
                    target=started+index
                    while time.monotonic()<target:time.sleep(.005)
                    for packet in packets_for(b1_block(index)):
                        client.sendall(tcp_frame(packet))
                    assert decode_packet(read_frame(client))[0]['type']==3
                    if index:
                        expected=index*200+199
                        state=wait_until(lambda: (s if (s:=get()).get('result') and s['result']['final_sequence']==expected else None),timeout=1)
                        arrivals.append(time.monotonic())
                    else:
                        assert get()['result'] is None
                intervals=[b-a for a,b in zip(arrivals,arrivals[1:])]
                assert all(.8<x<1.2 for x in intervals),intervals
                assert state['dropped_windows']==0
                post('/api/inference/model',{'model':'SVM_RBF'})
                assert get()['active_model'] is None and get()['result'] is None
                wait_until(lambda:get()['active_model']=='SVM_RBF')
            result=dict(source='REPLAY TCP SINTÉTICO; no prueba física ni dataset',
                        predictions=4,final_sequence=999,intervals_s=intervals,
                        load_http_response_ms=load_responses,
                        overlap_samples=200,window_samples=400,dropped_windows=0,
                        model_switch_clears_result=True,no_training_files=server.store.blocks==0)
            (args.out/'smoke.json').write_text(json.dumps(result,indent=2))
            print(json.dumps(result),flush=True)
        finally:
            gui.shutdown()
            gui.server_close()
            server.close()


if __name__=='__main__':
    main()
