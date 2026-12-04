from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import lab


MANUAL = lab.transfer_id('SARC0002')
OTHER_MANUAL = lab.transfer_id('SARC0003')
LIMIT = lab.sg.savedit.AUTOSAVE_MAX


class CapacityTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        official = root / 'SaveGarage'
        data = root / 'SaveGarageTestLab'
        self.console = official / 'consoles/000000000001'
        self.sessions = self.console / 'sessions'
        self.retained = data / 'consoles' / self.console.name / 'templates'
        self.sessions.mkdir(parents=True)
        self.source = root / 'SARC0002'
        self.payload = self.enterContext(patch.object(lab, 'read_payload'))
        self.enterContext(patch.object(lab, 'OFFICIAL', official))
        self.enterContext(patch.object(lab, 'DATA', data))
        self.enterContext(patch.object(lab.sg.money, 'repad', side_effect=lambda data: data))
        self.enterContext(patch.object(lab.sg, 'sfo_account_of', return_value='test-account'))
        self.enterContext(patch.object(lab, 'slot_matches', return_value=True))
        self.enterContext(patch.object(lab, 'inspect_template', side_effect=lambda directory, profile:
                                     lab.Template(directory, profile, 1, '00000001', 'test-title')))

    def backup(self, directory, **capacities):
        directory.joinpath('orig').mkdir(parents=True)
        for name, capacity in capacities.items():
            slot = directory / 'dec' / name
            slot.joinpath('sce_sys').mkdir(parents=True)
            slot.joinpath('sce_sys/param.sfo').touch()
            slot.joinpath(lab.sg.inner_name(name)).write_bytes(b'JSAV')
            with (directory / 'orig' / name).open('wb') as image:
                image.truncate(capacity)
        for name in lab.PROFILE:
            directory.joinpath('orig', name).touch()
        return directory

    def test_large_save_uses_retained_backup_when_history_is_empty(self):
        self.payload.return_value = bytes(LIMIT + 1)
        backup = self.backup(self.retained / '20261203-080627', **{MANUAL: LIMIT + 1, lab.AUTOSAVE: 2 * LIMIT})
        template, target = lab.find_template(self.source, restoration=True)
        self.assertEqual((template.directory, target), (backup, MANUAL))
        self.assertEqual(lab.recovery_targets(target, LIMIT + 1), (MANUAL,))

    def test_undersized_preferred_slot_uses_another_manual(self):
        self.payload.return_value = bytes(LIMIT + 1)
        self.backup(self.sessions / '20261203-000001', **{
            MANUAL: LIMIT, OTHER_MANUAL: LIMIT + 1, lab.AUTOSAVE: 2 * LIMIT})
        _, target = lab.find_template(self.source, restoration=True)
        self.assertEqual(target, OTHER_MANUAL)
        with self.assertRaisesRegex(lab.LabError, 'No compatible local backup'):
            lab.find_template(self.source, MANUAL, restoration=True)

    def test_only_compatible_backup_can_supply_the_destination_slots(self):
        self.payload.return_value = bytes(LIMIT)
        self.backup(self.sessions / '20261203-000002', **{MANUAL: LIMIT, lab.AUTOSAVE: LIMIT - 1})
        older = self.backup(self.sessions / '20261203-000001', **{MANUAL: LIMIT, lab.AUTOSAVE: 2 * LIMIT})
        template, target = lab.find_template(self.source, restoration=True)
        self.assertEqual((template.directory, target), (older, MANUAL))
        self.assertEqual(lab.recovery_targets(target, LIMIT), (MANUAL, lab.AUTOSAVE))

    def test_autosave_limit_applies_to_explicit_and_automatic_targets(self):
        self.backup(self.sessions / '20261203-000001', **{MANUAL: 2 * LIMIT, lab.AUTOSAVE: 2 * LIMIT})
        autosave = self.source.with_name('memory.dat')
        self.payload.return_value = bytes(LIMIT)
        self.assertEqual(lab.find_template(autosave, restoration=True)[1], lab.AUTOSAVE)
        self.payload.return_value = bytes(LIMIT + 1)
        self.assertEqual(lab.find_template(autosave, restoration=True)[1], MANUAL)
        with self.assertRaisesRegex(lab.LabError, 'No compatible local backup'):
            lab.find_template(autosave, lab.AUTOSAVE, restoration=True)
