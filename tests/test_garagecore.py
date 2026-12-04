import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import garagecore as gc
import lab
from tests.synthetic import empty_garage, garage


class GarageTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.source = self.root / 'memory.dat'
        self.source.write_bytes(empty_garage())
        self.enterContext(patch.object(lab, 'DATA', self.root / 'data'))

    def model(self, session, name):
        return next(v for v in gc.variants(session) if v['model'] == '%08x' % garage.J(name))

    def test_add_replace_remove_and_export(self):
        session = gc.load(self.source)
        self.assertEqual(len(gc.free_spots(session)), 2)
        plan = gc.Plan(session)
        model = self.model(session, 'chavosxs')
        plan.add(model)
        payload, log = plan.preview()
        self.assertTrue(log)
        added = gc.export(plan, payload)
        self.assertEqual(added['sha256'], hashlib.sha256(payload).hexdigest())
        self.assertEqual((added['backup'] / self.source.name).read_bytes(), self.source.read_bytes())
        self.assertEqual(self.source.read_bytes(), session.data)

        session = gc.load(added['path'])
        [vehicle] = session.vehicles
        plan = gc.Plan(session)
        plan.remove(vehicle)
        replacement = self.model(session, 'comet7')
        plan.replace(vehicle, replacement)
        payload, _ = plan.preview()
        result = gc.export(plan, payload)
        session = gc.load(result['path'])
        [after] = session.vehicles
        self.assertEqual(after['spotId'], vehicle['spotId'])
        self.assertEqual(after['model'], replacement['model'])

        plan = gc.Plan(session)
        plan.remove(after)
        output, _ = plan.preview()
        self.assertEqual(garage.read(output)['vehicles'], [])
        self.assertEqual(len(gc.free_spots(gc.load(gc.export(plan, output)['path']))), 2)

    def test_no_private_presets_or_experimental_models(self):
        session = gc.load(self.source)
        self.assertNotIn('standouts', session.model)
        self.assertTrue(gc.variants(session))
        self.assertTrue(all(not v['special'] and not v['noRecord']
                            and v['tag'] not in ('garage_unseen', 'edition') for v in gc.variants(session)))
