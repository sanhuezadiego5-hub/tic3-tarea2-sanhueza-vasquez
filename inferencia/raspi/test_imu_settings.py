import os
from pathlib import Path
import unittest
from imu_protocol import decode_packet
from imu_settings import DEFAULTS,encode_config,decode_config,validate_config


class SettingsTests(unittest.TestCase):
    def test_fixed_contract_and_c_fixture(self):
        self.assertEqual(decode_config(encode_config(DEFAULTS)),DEFAULTS)
        self.assertFalse(any('gyro' in k for k in DEFAULTS))
        if 'TIC3_CONFIG_FIXTURE' in os.environ:
            h,payload=decode_packet(Path(os.environ['TIC3_CONFIG_FIXTURE']).read_bytes())
            self.assertEqual((h['type'],h['window_seq']),(9,3))
            self.assertEqual(decode_config(payload),DEFAULTS)

    def test_any_setting_change_or_legacy_config_is_rejected(self):
        alternatives=dict(accel_hz=100,accel_range=4,interval_ms=1000,accel_samples=3999,
                          mode='sequential',transport='udp',format='json',blocks=3)
        for key,value in alternatives.items():
            with self.subTest(key=key),self.assertRaises(ValueError):validate_config(dict(DEFAULTS,**{key:value}))
        with self.assertRaises(ValueError):validate_config(dict(DEFAULTS,accel_hz=200.0))
        with self.assertRaises(ValueError):validate_config(dict(DEFAULTS,gyro_hz=200))
        payload=bytearray(encode_config(DEFAULTS));payload[24]=0
        with self.assertRaisesRegex(ValueError,'firmware'):decode_config(payload)
