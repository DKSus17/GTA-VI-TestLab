# Copyright (C) 2026 DKSuspect. GNU GPL v3. See LICENSE.
"""Download a fresh PS5 session with the vendored Save Garage transfer engine."""

import json
from pathlib import Path
import re
from subprocess import TimeoutExpired

import lab
from lab import sg


def select_console():
    sg.stage('download_discovery')
    try:
        last = lab.json_file(lab.OFFICIAL / 'last_console.json')
    except (OSError, ValueError):
        last = {}
    if not isinstance(last, dict):
        last = {}
    consoles = sg.discover()
    wanted = str(last.get('hostId', '')).lower()
    if lab.HOST_ID.fullmatch(wanted):
        current = next((c for c in consoles if c['hostId'].lower() == wanted), None)
        if current is None and last.get('host'):
            reply = sg.probe_host(last['host'])
            if reply and reply['hostId'].lower() == wanted:
                current = reply
        if current:
            return current
        if consoles:
            raise lab.LabError('The PS5 selected in Save Garage did not respond. Select the intended PS5 in Save Garage.')
    if not consoles:
        raise lab.LabError('No PS5 responded. Turn on the console and check that it is on the same local network.')
    if len(consoles) != 1:
        raise lab.LabError('Several PS5 consoles responded. Select the intended PS5 in Save Garage and try again.')
    return consoles[0]


def download():
    lab.activate_garlic('Download from PS5')
    try:
        console = select_console()
    except TimeoutExpired as exc:
        raise lab.LabError('PS5 discovery timed out. Check the console and your local network.') from exc
    lab.check_cancelled()
    if not lab.HOST_ID.fullmatch(console['hostId']) or not re.fullmatch(r'[0-9a-fA-F]{8}', console['firmware']):
        raise lab.LabError('The PS5 returned an invalid console or firmware ID.')
    sg.STATE['console'] = console
    sg.CFG['rememberPairing'] = True
    pair = sg.prefix_path()
    official = lab.OFFICIAL / 'consoles' / console['hostId'] / pair.name
    if sg._valid_prefix(official):
        pair.parent.mkdir(parents=True, exist_ok=True)
        sg.write_private(pair, official.read_bytes())
    sg.refresh_paired()
    if not sg.STATE['paired']:
        sg.job_pair()
    lab.check_cancelled()
    sg.job_download(reuse=False)
    lab.check_cancelled()
    return record_download(sg.STATE)


def record_download(state):
    session = Path(state['session'])
    sg.stage('download_verifying')
    if not sg.backup_ready(session, state['user']['id'], state['title'], state['entryId']):
        raise lab.LabError('The downloaded files do not match the PS5 transfer manifest.')
    slots = []
    for slot in state['slots']:
        path = Path(slot['dir']) / slot['inner']
        slots.append({'file': slot['inner'], 'savedAt': sg.savetimes.checked(slot['savedAt']),
                      'bytes': path.stat().st_size, 'sha256': sg.backup_digest(path),
                      'path': path.relative_to(session).as_posix()})
    slots.sort(key=lambda slot: slot['savedAt'] or '', reverse=True)
    report = {'state': 'downloaded_from_ps5', 'slots': slots,
              'skipped': [sg.inner_name(slot['file']) for slot in state['skipped']]}
    sg.write_private(session / 'download.json', json.dumps(report, indent=2) + '\n')
    sg.stage('download_ready')
    return session, report
