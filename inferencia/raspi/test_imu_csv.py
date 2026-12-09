import csv
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from imu_control import CaptureControl
from imu_server import BlockStore
from imu_storage import CSV_FIELDS,encode_csv
from imu_settings import DEFAULTS
from capture_test_utils import sample_block


class CSVTests(unittest.TestCase):
    def test_schema_units_and_nominal_timing(self):
        rows=list(csv.DictReader(io.StringIO(encode_csv(sample_block()).decode())))
        self.assertEqual(tuple(rows[0]),('timestamp','sujeto','ax','ay','az','label'))
        self.assertEqual(len(rows),400)
        self.assertEqual([rows[i]['timestamp'] for i in (0,1,399)],['0','5','1995'])
        self.assertEqual(float(rows[0]['ax']),-8)
        self.assertAlmostEqual(float(rows[0]['az']),32767*8/32768)
        with self.assertRaises(ValueError):encode_csv(dict(sample_block(),stream=1))

    def test_session_orders_windows_and_discards_partial_tail(self):
        with tempfile.TemporaryDirectory() as folder:
            store=BlockStore(folder);control=store.control=CaptureControl(store)
            peer=control.register((10,20),('127.0.0.1',1))
            peer.update(reported=0,confirmed_command=0,effective_config=dict(DEFAULTS))
            control.command('start',dict(sujeto='S01',label='Trotar'))
            store.save(sample_block(1),'tcp','binary');store.save(sample_block(0),'tcp','binary')
            peer['preview']['acceleration']=dict(last_count=850)
            control.command('stop');control.report((10,20),('127.0.0.1',1),2,0)
            session=peer['session']
            with Path(session['training_csv']).open(newline='') as file:
                rows=list(csv.DictReader(file))
            self.assertEqual(len(rows),800)
            self.assertEqual([rows[i]['timestamp'] for i in (399,400,799)],['1995','2000','3995'])
            self.assertEqual({r['label'] for r in rows},{'Trotar'})
            self.assertEqual(session['discarded_partial_samples'],50)
            self.assertEqual(store.samples,{'acceleration':800})
            before=Path(session['training_csv']).read_bytes()
            def broken(*args):
                yield b'partial'
                raise OSError('export failed')
            with patch('imu_server.training_csv_chunks',broken),self.assertRaises(OSError):
                store.export_training_session(session)
            self.assertEqual(Path(session['training_csv']).read_bytes(),before)

    def test_metadata_is_required_and_labels_are_strict(self):
        with tempfile.TemporaryDirectory() as folder:
            c=CaptureControl(BlockStore(folder))
            for meta in ({'sujeto':'','label':'Caminar'},{'sujeto':'S01','label':'Bailar'},{}):
                with self.assertRaises(ValueError):c.command('start',meta)
