"""Versioned binary capture files; sample records keep the wire's !IIhhh layout."""
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import struct
import re
import unicodedata

from imu_protocol import FIELDS, RECORD
from imu_settings import validate_capture_block

MAGIC = b'TIC3BIN\x01'
PREFIX = struct.Struct('!8sI')
ARRAYS = {'sample_seq', 'read_us', 'values', '_raw_records'}
IDENTITY_FIELDS = tuple(k for k in FIELDS if k not in {
    'magic', 'version', 'type', 'fragment_index', 'fragment_count',
    'sample_offset', 'fragment_samples', 'payload_bytes', 'crc32'})


def records(block):
    raw = block.get('_raw_records')
    if raw is None:
        raw = b''.join(RECORD.pack(seq, timestamp - block['window_start_us'],
                                  *block['values'][3*i:3*i+3])
                       for i, (seq, timestamp) in enumerate(zip(block['sample_seq'], block['read_us'])))
    if len(raw) != block['sample_count'] * RECORD.size:
        raise ValueError('invalid stored sample count')
    return raw


def fingerprint(block):
    """Encoding-independent identity, also usable with historical JSON captures."""
    header = {k: block[k] for k in IDENTITY_FIELDS}
    return hashlib.sha256(json.dumps(header, sort_keys=True, separators=(',', ':')).encode()
                          + records(block)).hexdigest()


def encode_block(block):
    metadata = {k: v for k, v in block.items() if k not in ARRAYS}
    header = json.dumps(metadata, separators=(',', ':'), allow_nan=False).encode()
    content = PREFIX.pack(MAGIC, len(header)) + header + records(block)
    return content + hashlib.sha256(content).digest()


def load_block(path):
    """Read a .bin or historical .json block into the same analysis structure."""
    path = Path(path)
    if path.suffix == '.json':
        return json.loads(path.read_text())
    content = path.read_bytes()
    if len(content) < PREFIX.size + 32:
        raise ValueError('truncated binary capture')
    magic, length = PREFIX.unpack_from(content)
    if magic != MAGIC or length > len(content) - PREFIX.size - 32:
        raise ValueError('invalid binary capture header')
    if hashlib.sha256(content[:-32]).digest() != content[-32:]:
        raise ValueError('binary capture checksum mismatch')
    block = json.loads(content[PREFIX.size:PREFIX.size + length])
    raw = content[PREFIX.size + length:-32]
    if block['sample_count'] * RECORD.size != len(raw):
        raise ValueError('invalid binary capture length')
    rows = list(RECORD.iter_unpack(raw))
    block.update(sample_seq=[r[0] for r in rows],
                 read_us=[block['window_start_us'] + r[1] for r in rows],
                 values=[v for r in rows for v in r[2:]])
    if fingerprint(block) != block['sha256']:
        raise ValueError('binary capture identity mismatch')
    return block


CSV_FIELDS = (
    'device_id', 'boot_id', 'session_id', 'stream', 'window_seq',
    'sample_seq', 'read_us', 'sample_hz', 'range',
    'x_raw', 'y_raw', 'z_raw', 'x_si', 'y_si', 'z_si', 'si_unit',
)


def encode_telemetry_csv(block):
    """One row per XYZ sample; read_us is the ESP FIFO-read time, not UTC."""
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(TELEMETRY_CSV_FIELDS)
    scale = block['scale_to_si']
    for seq, offset, x, y, z in RECORD.iter_unpack(records(block)):
        writer.writerow((
            f"{block['device_id']:016x}", f"{block['boot_id']:016x}",
            block.get('session_id') or '', block['stream_name'], block['window_seq'],
            seq, block['window_start_us'] + offset, block['sample_hz'], block['range'],
            x, y, z, x * scale, y * scale, z * scale, block['si_unit'],
        ))
    return output.getvalue().encode('utf-8')


CSV_FIELDS = ('timestamp', 'sujeto', 'ax', 'ay', 'az', 'label')


def training_csv_chunks(blocks, sujeto, label):
    """Stream accelerometer rows in g at nominal ODR, relative to first sample.

    Only complete 400-sample windows are admitted by the capture receiver.
    blocks must be ordered by window_seq and belong to one capture/configuration.
    """
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(CSV_FIELDS)
    yield output.getvalue().encode('utf-8')
    first_seq = None
    hz = None
    expected_seq = None
    expected_window = None
    for block in blocks:
        validate_capture_block(block)
        if ((expected_seq is not None and block['sample_seq'][0] != expected_seq)
                or (expected_window is not None and block['window_seq'] != expected_window)):
            raise ValueError('Captura con una ventana faltante; no se exporta como dataset válido')
        expected_seq = (block['sample_seq'][-1] + 1) & 0xffffffff
        expected_window = block['window_seq'] + 1
        if block['stream'] != 0:
            raise ValueError('El CSV de entrenamiento solo admite aceleración')
        if hz is not None and hz != block['sample_hz']:
            raise ValueError('No se pueden mezclar frecuencias en un CSV de entrenamiento')
        hz = block['sample_hz']
        if hz <= 0:
            raise ValueError('Frecuencia de muestreo inválida')
        scale = block['range'] / 32768
        output.seek(0)
        output.truncate(0)
        for seq, _offset, x, y, z in RECORD.iter_unpack(records(block)):
            if first_seq is None:
                first_seq = seq
            timestamp = ((seq - first_seq) & 0xffffffff) * 1000 / hz
            writer.writerow((format(timestamp, '.6f').rstrip('0').rstrip('.'),
                             sujeto, x * scale, y * scale, z * scale, label))
        yield output.getvalue().encode('utf-8')


def encode_csv(block):
    if block['stream'] != 0:
        raise ValueError('Solo se guarda aceleración')
    return b''.join(training_csv_chunks([block], block.get('sujeto', 'sin_sujeto'),
                                       block.get('label', 'sin_etiquetar')))


def training_relative_path(session):
    """Readable, deterministic filename; keep original labels inside the CSV."""
    def component(value):
        ascii_text = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode()
        return re.sub(r'[^A-Za-z0-9_-]+', '_', ascii_text).strip('_-')[:60] or 'sin_nombre'

    subject, activity = component(session['sujeto']), component(session['label'])
    # The full session id guarantees distinct files even for simultaneous captures.
    identity = session['id']
    if not re.fullmatch(r'[A-Za-z0-9_-]+', identity):
        raise ValueError('Identificador de sesión inválido')
    started = session.get('requested_start_utc')
    stamp = (datetime.fromisoformat(started).astimezone(timezone.utc).strftime('%Y%m%d_%H%M%S_UTC')
             if started else 'sin_fecha')
    name = f'{subject}_{activity}_{stamp}_{identity}.csv'
    return Path(subject) / activity / name
