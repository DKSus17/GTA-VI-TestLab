import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import downloadlab
import lab
from lab import LabError, sg, transfer_id
from poc import dt_backend


class DownloadBackendTests(unittest.TestCase):
    def test_paired_console_with_automatic_hardware_reaches_command_channel(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        prefix = root / 'pairing.bin'
        prefix.write_bytes(b'p' * 32)
        options = {
            'oracleHost': '127.0.0.1', 'clientHost': '192.0.2.1', 'interface': '',
            'output': str(root / 'lib'), 'systemVersion': '14400005',
            'hostId': '001122334455', 'hardware': 0, 'approvalPrefixPath': str(prefix),
        }
        response = b'HTTP/1.1 200 OK\nhost-id:001122334455\nsystem-version:14400005\n'
        self.enterContext(patch.object(dt_backend, 'launch_console', return_value=response))
        emit = self.enterContext(patch.object(dt_backend, 'emit'))
        channel = self.enterContext(patch.object(dt_backend, 'DtChannel', side_effect=ConnectionRefusedError))

        with self.assertRaises(ConnectionRefusedError):
            dt_backend.download(options)

        emit.assert_any_call('log', message='Power request hardware ID: 3')
        channel.assert_called_once_with('192.0.2.1', 1004, '127.0.0.1', 9022, version=0x140)


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.session = Path(self.enterContext(TemporaryDirectory())) / '20261204-120000'
        self.owner = '00000001'
        self.title = 'PPSA01547'
        self.live = self.session / 'lib/Saves' / self.owner / self.title
        self.live.mkdir(parents=True)
        self.original = self.session / 'orig'
        self.original.mkdir()
        self.enterContext(patch.object(sg, 'stage'))
        self.state = {'session': str(self.session), 'user': {'id': self.owner}, 'title': self.title,
                      'entryId': 7, 'slots': [], 'skipped': []}
        hashes = {}
        rows = []
        for file, saved_at in [('SARC0002', '2026-12-03T22:15:00Z'), ('memory.dat', '2026-12-04T08:30:00Z'),
                               ('SARC0003', None)]:
            name = transfer_id(file)
            data = name.encode()
            (self.original / name).write_bytes(data)
            (self.live / name).write_bytes(data)
            hashes[name] = hashlib.sha256(data).hexdigest()
            rows.append({'file': name, 'size': len(data), 'sha256': hashes[name]})
            decrypted = self.session / 'dec' / name
            decrypted.mkdir(parents=True)
            (decrypted / file).write_bytes(file.encode())
            self.state['slots'].append({'dir': str(decrypted), 'inner': file, 'savedAt': saved_at})
        (self.original / 'hashes.json').write_text(json.dumps(hashes), encoding='utf-8')
        metadata = self.session / 'lib/Transfer-Metadata'
        metadata.mkdir()
        (metadata / 'manifest.json').write_text(json.dumps({'7': {'files': rows}}), encoding='utf-8')

    def test_records_original_ps5_download_in_save_time_order(self):
        session, report = downloadlab.record_download(self.state)
        latest = report['slots'][0]
        self.assertEqual(report['state'], 'downloaded_from_ps5')
        self.assertEqual([slot['file'] for slot in report['slots']], ['memory.dat', 'SARC0002', 'SARC0003'])
        self.assertEqual((session / latest['path']).read_bytes(), b'memory.dat')
        self.assertEqual(latest['sha256'], hashlib.sha256(b'memory.dat').hexdigest())
        self.assertEqual(latest['bytes'], len(b'memory.dat'))
        self.assertEqual(json.loads((session / 'download.json').read_text('utf-8')), report)
        self.assertEqual((self.original / transfer_id('memory.dat')).read_bytes(), transfer_id('memory.dat').encode())

    def test_corrupt_transfer_does_not_publish_download_report(self):
        file = self.live / transfer_id('memory.dat')
        file.write_bytes(b'0' * file.stat().st_size)
        with self.assertRaisesRegex(LabError, 'transfer manifest'):
            downloadlab.record_download(self.state)
        self.assertFalse((self.session / 'download.json').exists())

    def test_existing_pairing_can_be_reused_on_a_fresh_installation(self):
        root = self.session.parent
        console = {'hostId': '001122334455', 'firmware': '14400000'}
        official = root / 'SaveGarage'
        relative = Path('consoles') / console['hostId'] / 'pairing-14400000.bin'
        (official / relative).parent.mkdir(parents=True)
        (official / relative).write_bytes(b'p' * 32)
        self.enterContext(patch.object(lab, 'OFFICIAL', official))
        self.enterContext(patch.object(lab, 'activate_garlic'))
        self.enterContext(patch.object(lab, 'check_cancelled'))
        self.enterContext(patch.object(downloadlab, 'select_console', return_value=console))
        self.enterContext(patch.object(sg, 'DATA', root / 'TestLab'))
        self.enterContext(patch.object(sg, 'STATE', {}))
        self.enterContext(patch.object(sg, 'CFG', {}))
        pair = self.enterContext(patch.object(sg, 'job_pair'))
        fetch = self.enterContext(patch.object(sg, 'job_download'))
        self.enterContext(patch.object(downloadlab, 'record_download'))

        downloadlab.download()

        self.assertEqual((sg.DATA / relative).read_bytes(), b'p' * 32)
        pair.assert_not_called()
        fetch.assert_called_once_with(reuse=False)


if __name__ == '__main__':
    unittest.main()
