"""Synthetic accelerometer windows; never writes into production datasets."""
import zlib
from imu_protocol import FIELDS, HEADER, RECORD, Reassembler


def sample_block(window=0, raw=False):
    block = dict.fromkeys(FIELDS, 0)
    start=1000000+window*2000000
    block.update(magic='TIC3',version=1,type=2,stream=0,flags=16,device_id=10,boot_id=20,
                 window_seq=window,sample_hz=200,range=8,interval_ms=2000,
                 window_start_us=start,window_end_us=start+2000000,sample_count=400,
                 sample_seq=[window*400+i for i in range(400)],
                 read_us=[start+i*5000 for i in range(400)],values=[-32768,0,32767]*400)
    if raw:
        block['_raw_records']=b''.join(RECORD.pack(window*400+i,i*5000,-32768,0,32767) for i in range(400))
    return block


def packets_for(block):
    packets=[]
    total=block['sample_count']
    for offset in range(0,total,78):
        n=min(78,total-offset)
        payload=b''.join(RECORD.pack(block['sample_seq'][i],block['read_us'][i]-block['window_start_us'],
                                     *block['values'][i*3:i*3+3]) for i in range(offset,offset+n))
        h=dict(block,magic=b'TIC3',fragment_index=offset//78,fragment_count=(total+77)//78,
               sample_offset=offset,fragment_samples=n,payload_bytes=len(payload),crc32=0)
        prefix=HEADER.pack(*(h[k] for k in FIELDS))
        h['crc32']=zlib.crc32(payload,zlib.crc32(prefix[:92])) & 0xffffffff
        packets.append(HEADER.pack(*(h[k] for k in FIELDS))+payload)
    return packets
