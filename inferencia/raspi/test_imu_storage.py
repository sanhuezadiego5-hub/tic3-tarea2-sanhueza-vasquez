from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from imu_server import BlockStore
from imu_storage import load_block,fingerprint
from capture_test_utils import sample_block


class StorageTests(unittest.TestCase):
    def test_integrity_replay_and_conflict(self):
        original=sample_block(raw=True)
        with tempfile.TemporaryDirectory() as folder:
            store=BlockStore(folder);path,created=store.save(original,'tcp','binary')
            self.assertTrue(created)
            recovered=load_block(path)
            self.assertEqual(fingerprint(recovered),fingerprint(original))
            self.assertEqual(recovered['read_us'],original['read_us'])
            self.assertFalse(BlockStore(folder).save(original,'tcp','binary')[1])
            changed=sample_block();changed['values'][0]+=1
            with self.assertRaisesRegex(ValueError,'conflicting'):store.save(changed,'tcp','binary')
            damaged=bytearray(path.read_bytes());damaged[-33]^=1;path.write_bytes(damaged)
            with self.assertRaisesRegex(ValueError,'checksum'):load_block(path)

    def test_rejects_other_sensor_sizes_rates_and_losses_before_writing(self):
        changes=[dict(stream=1),dict(sample_hz=100),dict(interval_ms=1000),dict(sample_count=399),
                 dict(sample_count=401),dict(flags=20),dict(fifo_errors=1),dict(fifo_skipped_frames=1),
                 dict(i2c_errors=1),dict(output_dropped_blocks=1)]
        for change in changes:
            with self.subTest(change=change),tempfile.TemporaryDirectory() as folder:
                store=BlockStore(folder)
                with self.assertRaises(ValueError):store.save(dict(sample_block(),**change),'tcp','binary')
                self.assertFalse(list(Path(folder).rglob('window-*')))
        with tempfile.TemporaryDirectory() as folder:
            store=BlockStore(folder)
            for transport,encoding in [('udp','binary'),('tcp','json')]:
                with self.assertRaises(ValueError):store.save(sample_block(),transport,encoding)
            b=sample_block();b['sample_seq'][10]+=1
            with self.assertRaisesRegex(ValueError,'faltantes'):store.save(b,'tcp','binary')
            b=sample_block();b['read_us'][10]+=1
            with self.assertRaisesRegex(ValueError,'5000'):store.save(b,'tcp','binary')

    def test_disk_failure_does_not_commit_and_can_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            store=BlockStore(folder)
            with patch('imu_server.os.fsync',side_effect=OSError('disk failure')):
                with self.assertRaises(OSError):store.save(sample_block(),'tcp','binary')
            self.assertEqual(store.blocks,0)
            self.assertFalse(list(Path(folder).rglob('window-*')))
            self.assertTrue(store.save(sample_block(),'tcp','binary')[1])
