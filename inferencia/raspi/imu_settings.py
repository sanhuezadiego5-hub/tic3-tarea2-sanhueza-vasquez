"""Static accelerometer contract: 200 Hz, 2 seconds, 400 samples per block."""
import struct

# Preserve the 32-byte wire envelope; obsolete sensor slots are reserved zeros.
# Byte 24 identifies the accelerometer-only contract (2), requiring new firmware.
CONFIG = struct.Struct('!HHHHIIIBBBB8s')
DEFAULTS = dict(accel_hz=200, accel_range=8, interval_ms=2000, accel_samples=4000,
                mode='parallel', transport='tcp', format='binary', blocks=2)
FIXED_CAPTURE = dict(DEFAULTS)
WINDOW_SAMPLES = 400
CONTRACT = b'\x02' + b'\x00' * 7
B1_CONTRACT = b'\x03' + b'\x00' * 7
B1_CONFIG = dict(DEFAULTS, interval_ms=1000, accel_samples=0)


def validate_config(config, allow_inference=False):
    if allow_inference and config == B1_CONFIG and all(type(config[k]) is type(v) for k, v in B1_CONFIG.items()):
        return dict(config)
    if not isinstance(config, dict) or set(config) != set(DEFAULTS):
        raise ValueError('Se requiere la configuración de aceleración exclusivamente')
    if any(type(config[k]) is not type(v) or config[k] != v for k, v in DEFAULTS.items()):
        raise ValueError('Captura estática: aceleración 200 Hz, ±8 g, 2000 ms, '
                         '400 muestras por ventana, paralelo, TCP, binario; 4000 muestras por captura')
    return dict(config)


validate_capture_config = validate_config


def encode_config(config):
    c = validate_config(config)
    return CONFIG.pack(c['accel_hz'], 0, c['accel_range'], 0, c['interval_ms'],
                       c['accel_samples'], 0, 1, 0, 0, c['blocks'], CONTRACT)


def decode_config(payload, allow_inference=False):
    if len(payload) != CONFIG.size:
        raise ValueError('Payload CONFIG inválido')
    a, reserved_rate, ar, reserved_range, interval, count, reserved_count, parallel, udp, fmt, blocks, contract = CONFIG.unpack(payload)
    if contract not in ((CONTRACT, B1_CONTRACT) if allow_inference else (CONTRACT,)) or reserved_rate or reserved_range or reserved_count:
        raise ValueError('Se requiere firmware de aceleración exclusivamente, contrato 2')
    result = validate_config(dict(accel_hz=a, accel_range=ar, interval_ms=interval,
                                accel_samples=count, mode='parallel' if parallel == 1 else 'invalid',
                                transport='tcp' if udp == 0 else 'invalid',
                                format='binary' if fmt == 0 else 'invalid', blocks=blocks), allow_inference=allow_inference)
    if (result == B1_CONFIG) != (contract == B1_CONTRACT):
        raise ValueError('Marcador de contrato incoherente')
    return result


def validate_inference_block(block):
    """Transporte B1 de 1 s; la ventana del modelo sigue siendo de 2 s."""
    if (block['stream'] != 0 or block['sample_hz'] != 200 or block['range'] != 8
            or block['flags'] != 16 or block['sample_count'] != 200 or block['interval_ms'] != 1000
            or block['window_end_us']-block['window_start_us'] != 1000000):
        raise ValueError('Transporte B1 requiere 200 muestras / 1 s')
    if len(block['sample_seq']) != 200 or len(block['values']) != 600:
        raise ValueError('Bloque B1 incompleto')
    if any(block[k] for k in ('buffer_dropped', 'fifo_skipped_frames', 'fifo_errors', 'i2c_errors', 'output_dropped_blocks')):
        raise ValueError('Bloque B1 con errores FIFO/I2C o descartes')
    first = block['sample_seq'][0]
    if any(((seq-first)&0xffffffff) != i for i,seq in enumerate(block['sample_seq'])):
        raise ValueError('Secuencia B1 discontinua')
    if block['read_us'] != [block['window_start_us']+i*5000 for i in range(200)]:
        raise ValueError('Reloj nominal B1 inválido')


def validate_capture_block(block):
    """Reject incompatible, incomplete or corrupted windows before any write/ACK."""
    if (block['stream'] != 0 or block['sample_hz'] != 200 or block['range'] != 8
            or block['interval_ms'] != 2000 or block['sample_count'] != WINDOW_SAMPLES
            or block['window_end_us'] - block['window_start_us'] != 2000000
            or block['flags'] != 16):
        raise ValueError('Solo se admiten ventanas completas de aceleración: 200 Hz, 2 s, 400 muestras')
    if any(block[k] for k in ('buffer_dropped', 'fifo_skipped_frames', 'fifo_errors', 'i2c_errors', 'output_dropped_blocks')):
        raise ValueError('Ventana con errores de adquisición; no es válida para entrenamiento')
    sequences = block['sample_seq']
    if len(sequences) != WINDOW_SAMPLES or any(
            ((seq - sequences[0]) & 0xffffffff) != i for i, seq in enumerate(sequences)):
        raise ValueError('Ventana con muestras faltantes o duplicadas')
    if block['read_us'] != [block['window_start_us'] + i * 5000 for i in range(WINDOW_SAMPLES)]:
        raise ValueError('Los tiempos nominales de la ventana deben avanzar 5000 us')
