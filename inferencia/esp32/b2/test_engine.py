"""Structural loader checks and portable C sanitizers."""
from pathlib import Path
import subprocess,struct
import tempfile
BASE=Path(__file__).resolve().parent
EXE=BASE.parents[1]/'ML_TIC3/2_esp32/prueba_pc/prueba_pc'
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'invalid.bin';original=(BASE/'paquetes/CNN.bin').read_bytes()
 cases=[original[:100],bytes(len(original))]
 for off,value in [(8,2),(12,8),(16,len(original)+4),(64+20*8,len(original)+4),(68+20*8,0xffffffff)]:
  bad=bytearray(original);struct.pack_into('<I',bad,off,value);cases.append(bad)
 for bad in cases:
  p.write_bytes(bad);r=subprocess.run([str(EXE),str(p),'predict'],input=b'',capture_output=True)
  assert r.returncode==5,r.returncode
print('7 malformed packages rejected')
