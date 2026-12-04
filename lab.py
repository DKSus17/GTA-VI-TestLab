# Copyright (C) 2026 DKSuspect. GNU GPL v3. See LICENSE.
"""Prepare and send an experimental story save using Save Garage 1.44.1."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import struct
import sys
import tempfile


UPSTREAM = Path(__file__).resolve().parent / 'upstream'
if not getattr(sys, 'frozen', False):
    sys.path[:0] = [str(UPSTREAM / folder) for folder in ('engine', 'engine/workers', 'vendor')]

import app as sg
import encsave
import featurelib as fl
import garage
import garlic
import xboxsave


OFFICIAL = sg.APP_SUPPORT / 'SaveGarage'
DATA = sg.APP_SUPPORT / 'SaveGarageTestLab'
MANUAL = re.compile(r'SARC\d{4}')
STAMP = re.compile(r'\d{8}-\d{6}')
HOST_ID = re.compile(r'[0-9a-f]{12}', re.I)
AUTOSAVE = sg.savedit.AUTOSAVE_FILE
PROFILE = ('sdimg_SAVEDATAPlayer', 'sdimg_SAVEDATASettingsProfileSettings')


class LabError(Exception):
    pass


@dataclass(frozen=True)
class Template:
    directory: Path
    profile: Path | None
    entry: int
    owner: str
    title: str

    @property
    def slots(self):
        return tuple(sorted(p.name for p in (self.directory / 'dec').iterdir()
                            if p.is_dir() and sg.SLOT_RE.fullmatch(p.name) and not sg.damaged(p.name, p)
                            and (self.directory / 'orig' / p.name).is_file()))

    def limit(self, name):
        size = (self.directory / 'orig' / name).stat().st_size
        return min(size, sg.savedit.AUTOSAVE_MAX) if name == AUTOSAVE else size


def recovery_targets(target, size):
    if target == AUTOSAVE or size > sg.savedit.AUTOSAVE_MAX:
        return (target,)
    return target, AUTOSAVE


def json_file(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def transfer_id(filename):
    if filename == 'memory.dat':
        return sg.savedit.AUTOSAVE_FILE
    return 'sdimg_SAVEDATA' + filename if MANUAL.fullmatch(filename) else None


def listed_files(folder):
    return sorted(path for path in folder.rglob('*') if transfer_id(path.name) and path.is_file())


def read_payload(path):
    if not transfer_id(path.name):
        raise LabError('Select memory.dat or a SARC slot file.')
    if path.stat().st_size > sg.MAX_RECOVERY:
        raise LabError('The file exceeds the Save Garage recovery size limit.')
    data = path.read_bytes()
    sg.validate_recovery(data)
    return data


def vehicles(data):
    save = fl.Save(data)
    view = garage._view(save.text(garage.SEC_INV))
    entries = fl.payload(save.text(garage.SEC_VEH), garage.SEC_VEH)[garage.K_RECORDS]
    records = {record[garage.K_REC_ID] & garage.M32: record for record in entries}
    if len(records) != len(entries):
        raise LabError('The save contains duplicate vehicle record IDs.')
    vehicles = []
    for row, car in zip(view['vehicles'], garage.read(data)['vehicles'], strict=True):
        cols = row['cols']
        key = cols[garage.V_KEY] & garage.M32
        raw = garage._record_raw(records[key]) if key in records else None
        if key and (not raw or not garage.record_words(raw)):
            raise LabError('A vehicle has a missing or invalid record.')
        plate = garage.record_plate(raw) if raw else None
        spec, model = struct.unpack_from('<II', raw, 16) if raw else (None, None)
        name = car['label']
        if model in garage.MODELS:
            name = garage.model_label(model)
        vehicles.append({'model': name, 'modelHash': model, 'spec': spec,
                         'plate': garage.plate_text(plate[2]) if plate else '',
                         'preset': cols[garage.V_PRESET] & garage.M32, 'spot': car['where'] or car.get('spotId')})
    return vehicles


def inspect_template(directory, profile):
    lib = directory / 'lib'
    metadata = lib / 'Transfer-Metadata'
    with closing(sqlite3.connect((metadata / 'metadata.db').as_uri() + '?mode=ro', uri=True)) as db:
        entries = db.execute('SELECT id, path FROM dir_entry_info_tbl ORDER BY id').fetchall()
    entry_file = directory / 'download-entry.txt'
    selected = entry_file.read_text(encoding='utf-8').strip() if entry_file.is_file() else None
    options = []
    for entry, name in entries:
        parts = name.strip('/').split('/')
        if len(parts) < 4 or parts[-1] not in sg.GTA_TITLES or not re.fullmatch(r'[0-9a-fA-F]{8}', parts[2]):
            continue
        if selected is not None and str(entry) != selected:
            continue
        candidate = Template(directory, profile, entry, parts[2], parts[-1])
        if candidate.slots:
            options.append(candidate)
    if len(options) != 1:
        raise LabError('The backup does not identify a single GTA VI account and title.')
    template = options[0]
    manifest = json_file(metadata / 'manifest.json')[str(template.entry)]['files']
    original = directory / 'orig'
    live = lib / 'Saves' / template.owner / template.title
    hashes = json_file(original / 'hashes.json')
    names = {r['file'] for r in manifest}
    if (len(names) != len(manifest) or names != set(hashes)
            or names != {p.name for p in sg.transfer_files(original)}
            or names != {p.name for p in sg.transfer_files(live)}):
        raise LabError('The original backup is incomplete.')
    for row in manifest:
        name = row['file']
        if row['sha256'] != hashes[name] or (live / name).stat().st_size != int(row['size']):
            raise LabError('The backup has modified slots.')
    if not sg.backup_ready(directory, template.owner, template.title, template.entry):
        raise LabError('The original backup does not match its manifest.')
    return template


def find_template(source, target=None, restoration=False):
    data = read_payload(source)
    size = len(sg.money.repad(data))
    preferred = target or transfer_id(source.name)
    profiles = [p for p in (OFFICIAL / 'consoles').glob('*') if p.is_dir() and HOST_ID.fullmatch(p.name)]
    last = OFFICIAL / 'last_console.json'
    if len(profiles) > 1 and last.is_file():
        host_id = json_file(last).get('hostId')
        profiles = [p for p in profiles if p.name.lower() == str(host_id).lower()] or profiles
    if len(profiles) > 1:
        raise LabError('Multiple PS5 consoles are saved. Select the intended console in Save Garage and try again.')
    profile = next(iter(profiles), None)
    candidates = []
    if profile:
        for root in (profile / 'sessions', DATA / 'consoles' / profile.name / 'templates'):
            candidates.extend(p for p in sorted(root.glob('*'), reverse=True)
                              if p.is_dir() and STAMP.fullmatch(p.name))
    if not candidates:
        raise LabError('No local GTA VI backups are available for the selected console. Use an original Save Garage backup.')
    source_sfo = source.parent / 'sce_sys/param.sfo'
    source_account = sg.sfo_fields(source_sfo)['_account'] if source_sfo.is_file() else None
    for directory in candidates:
        try:
            template = inspect_template(directory, profile)
            slots = template.slots
            names = (preferred,)
            if target is None and (preferred != AUTOSAVE or size > sg.savedit.AUTOSAVE_MAX):
                names += tuple(n for n in slots if n not in (preferred, AUTOSAVE))
            if restoration:
                if not all((directory / 'orig' / name).is_file() for name in (*PROFILE, AUTOSAVE)):
                    continue
                metadata = directory / 'lib/Transfer-Metadata/metadata.db'
                account = sg.sfo_account_of(metadata, template.owner)
                if not account or (source_account and account != source_account):
                    continue
            else:
                account = source_account
        except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, LabError, sg.Fail):
            continue
        for name in names:
            targets = recovery_targets(name, size) if restoration else (name,)
            try:
                if all(n in slots and size <= template.limit(n)
                       and slot_matches(template, n, data, account, restoration) for n in targets):
                    return template, name
            except (OSError, ValueError, KeyError, struct.error, sg.Fail):
                continue
    raise LabError(f'No compatible local backup was found for this {size:,}-byte save. '
                   'Use an original backup with a matching account and a slot large enough for the save.')


def slot_matches(template, name, data, account, restoration):
    slot = template.directory / 'dec' / name
    sg.validate_recovery(data, (slot / sg.inner_name(name)).read_bytes())
    if not account:
        return True
    sfo = sg.sfo_fields(slot / 'sce_sys/param.sfo')
    return sfo['_account'] == account and (not restoration or (
        sfo.get('TITLE_ID') == template.title and sfo.get('SAVEDATA_DIRECTORY') == name.removeprefix('sdimg_')
        and not encsave.sce_sys_problem(slot)
        and encsave.image_size_of(slot) == (template.directory / 'orig' / name).stat().st_size))


def prepare(source, target, template, output, expected=None):
    if target not in template.slots:
        raise LabError('The slot is missing from the compatible backup.')
    original = read_payload(source)
    if expected is not None and hashlib.sha256(original).hexdigest() != expected:
        raise LabError('The selected file changed after it was opened. Open it again.')
    slot = template.directory / 'dec' / target
    inner = sg.inner_name(target)
    reference = (slot / inner).read_bytes()
    sg.validate_recovery(original, reference)
    packed = sg.money.repad(original)
    limit = template.limit(target)
    if len(packed) > limit:
        raise LabError(f'The slot holds {limit:,} bytes. The save requires {len(packed):,} bytes.')
    inventory = vehicles(original)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.prepare-', dir=output) as temp:
        staged = Path(temp) / target
        shutil.copytree(slot, staged, copy_function=shutil.copyfile)
        (staged / inner).write_bytes(packed)
        reread = (staged / inner).read_bytes()
        sg.validate_recovery(reread, reference)
        if reread != packed or vehicles(reread) != inventory:
            raise LabError('The prepared slot differs from the selected save.')
        installed = output / target
        staged.rename(installed)
    return {'path': installed / inner, 'target': inner, 'bytes': len(reread), 'limit': limit,
            'sha256': hashlib.sha256(reread).hexdigest(), 'vehicles': inventory,
            'template': template.directory.name}


def activate_garlic(action='Send to PS5'):
    """Use the user's current Save Garage sign-in without copying its credentials."""
    try:
        cfg = json_file(OFFICIAL / 'config.json')
    except (OSError, ValueError):
        cfg = {}
    signin = sg.stored_signin(cfg)
    if not signin:
        raise LabError(f'Sign in to GarlicSaves in Save Garage on this computer and select {action} again.')
    proxy = cfg.get('proxy')
    if proxy is None:
        proxy = garlic.Garlic.detect_proxy()
    if (sg.G.server, sg.G.key, sg.G.proxy) != (garlic.DEFAULT_SERVER, signin['key'], proxy):
        sg.G = garlic.Garlic(key=signin['key'], proxy=proxy)
    sg.ACCOUNT['signin'] = signin
    sg.W = sg.G
    sg.LOCAL_WORKER = None
    if sg.RELAY['r'] is not None:
        sg.RELAY['r'].g = sg.G
        sg.RELAY['r'].local = None
    sg.DATA = DATA
    DATA.mkdir(parents=True, exist_ok=True)


def check_cancelled():
    if sg.CANCEL.is_set():
        raise LabError('Transfer cancelled.')


def send(source, target, template, expected):
    if template.profile is None:
        raise LabError('Sending requires a local Save Garage backup from the target PS5.')
    activate_garlic()
    if (OFFICIAL / 'last_console.json').is_file():
        shutil.copyfile(OFFICIAL / 'last_console.json', DATA / 'last_console.json')
    sg.stage('discovering')
    consoles = sg.discover()
    console = next((c for c in consoles if c['hostId'].lower() == template.profile.name.lower()), None)
    check_cancelled()
    if console is None:
        raise LabError('The PS5 associated with this backup did not respond to discovery.')
    firmware = console['firmware']
    if not re.fullmatch(r'[0-9a-fA-F]{8}', firmware):
        raise LabError('The PS5 returned an invalid firmware version.')
    pair = template.profile / f'pairing-{firmware}.bin'
    sg.STATE.update(console=console)
    sg.CFG['rememberPairing'] = True
    dest_pair = sg.prefix_path()
    dest_pair.parent.mkdir(parents=True, exist_ok=True)
    if sg._valid_prefix(pair):
        sg.write_private(dest_pair, pair.read_bytes())
    sg.refresh_paired()
    if not sg.STATE['paired']:
        raise LabError('Pair the current PS5 firmware in Save Garage or GarlicTransfer.')
    with verified_session(source, target, template, expected):
        try:
            sg.job_upload()
            progress = sg.JOB['progress']
            sg.log(f'Files confirmed by the PS5: {progress["files"]}/{progress["total"]} files.')
        finally:
            # The Windows transfer process can still have the temporary library open.
            process = sg.PROC['p']
            sg.kill_proc()
            if process is not None:
                process.wait(timeout=5)


def stage_template(template, targets, retained, session):
    """Copy the game's profile, settings and the native templates for the new story slots."""
    source_lib = template.directory / 'lib'
    metadata = session / 'lib/Transfer-Metadata'
    metadata.mkdir(parents=True)
    source_metadata = source_lib / 'Transfer-Metadata'
    entry_id = str(template.entry)
    entry = json_file(source_metadata / 'manifest.json')[entry_id]
    required = set(targets) | set(retained)
    rows = [row for row in entry['files'] if row['file'] in required]
    names = {row['file'] for row in rows}
    prefix = f'/user/home/{template.owner}/savedata_prospero/{template.title}/'
    if names != required or len(rows) != len(names) or any(row['path'] != prefix + row['file'] for row in rows):
        raise LabError('The backup must include the player profile, settings and all restoration slots.')
    (metadata / 'manifest.json').write_text(
        json.dumps({entry_id: {'files': rows, 'final_header': entry['final_header']}}), encoding='utf-8')
    shutil.copyfile(source_metadata / 'metadata.db', metadata / 'metadata.db')
    registry = source_metadata / 'user-registry.json'
    if registry.is_file():
        shutil.copyfile(registry, metadata / registry.name)

    relative = Path('Saves', template.owner, template.title)
    live = session / 'lib' / relative
    live.mkdir(parents=True)
    original = session / 'orig'
    original.mkdir()
    hashes = json_file(template.directory / 'orig/hashes.json')
    for row in rows:
        name = row['file']
        shutil.copyfile(source_lib / relative / name, live / name)
        shutil.copyfile(template.directory / 'orig' / name, original / name)
    (original / 'hashes.json').write_text(json.dumps({name: hashes[name] for name in names}), encoding='utf-8')
    for target in targets:
        shutil.copytree(template.directory / 'dec' / target, session / 'dec' / target, copy_function=shutil.copyfile)


def verify_image(image, reference, prepared, account, work):
    target = image.name
    try:
        encsave.check_result(image, reference.stat().st_size)
        decrypted = Path(sg.W.decrypt(str(image), str(work / 'reopened'),
                                     on_status=lambda status: sg.log('GarlicSaves (verification): ' + str(status))))
        check_cancelled()
        actual = (decrypted / sg.inner_name(target)).read_bytes()
        sg.validate_recovery(actual, prepared)
        if sg.money.repad(actual) != prepared:
            raise LabError('The decrypted save differs from the selection.')
        if encsave.sce_sys_problem(decrypted) or encsave.image_size_of(decrypted) != image.stat().st_size:
            raise LabError('The encrypted image is missing slot metadata.')
        sfo = sg.sfo_fields(decrypted / 'sce_sys/param.sfo')
        if (sfo['_account'] != account or sfo.get('SAVEDATA_DIRECTORY') != target.removeprefix('sdimg_')
                or sfo.get('TITLE_ID') != image.parent.name):
            raise LabError('The encrypted image belongs to a different account, title or slot.')
        asav = xboxsave.unwrap_slayer((decrypted / 'chives.dat').read_bytes())
        header = xboxsave.parse_header(asav)
        xboxsave.check_story_header(header, len(asav))
        slot = xboxsave.AUTOSAVE_SLOT if target == AUTOSAVE else sg.inner_name(target)
        if (header.version != 1 or header.slot != slot or header.index != int(slot[4:])
                or bool(header.autosave) != (target == AUTOSAVE) or header.decoded != len(actual) + xboxsave.HDR):
            raise LabError('The ASAV header does not identify the expected slot.')
    except (encsave.EncSaveError, xboxsave.XboxSaveError) as exc:
        raise LabError(f'The {sg.inner_name(target)} image is invalid for PS5.') from exc


@contextmanager
def verified_session(source, target, template, expected):
    sessions = sg.console_dir() / 'sessions'
    sessions.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='testlab-', dir=DATA) as scratch:
        work = Path(scratch)
        sg.stage('recover_check')
        prepared = prepare(source, target, template, work / 'prepared', expected)
        payload = prepared['path'].read_bytes()
        targets = recovery_targets(target, len(payload))
        retained = PROFILE if AUTOSAVE in targets else (*PROFILE, AUTOSAVE)
        if AUTOSAVE in retained:
            sg.log(f'The save exceeds the autosave limit. Restoring it to {prepared["target"]} '
                   'with the original autosave. Choose the manual slot in Load Game.')
        with tempfile.TemporaryDirectory(prefix='template-', dir=sessions) as private:
            session = Path(private)
            stage_template(template, targets, retained, session)
            slots = [sg.read_slot(name, session / 'dec' / name) for name in targets]
            metadata = session / 'lib/Transfer-Metadata/metadata.db'
            account = sg.sfo_account_of(metadata, template.owner)
            if not account or any(slot['account'] != account for slot in slots):
                raise LabError('The template slot does not belong to the backup account.')
            selection = secrets.token_hex(12)
            users = sg.ps5_users(session / 'lib')
            owner = next((u for u in users if u['id'].lower() == template.owner.lower()), None)
            if owner is None:
                raise LabError('The backup account is missing from the transfer metadata.')
            sg.STATE.update(session=str(session), user=owner, entryId=template.entry, title=template.title,
                            slots=slots, selectionId=selection, readyToUpload=False)
            try:
                for name in targets:
                    check_cancelled()
                    sg.job_recover(name, sg.STATE['selectionId'], payload)
                check_cancelled()
                sg.stage('verifying')
                recovered = Path(sg.STATE['session'])
                lib = recovered / 'lib'
                images = lib / 'Saves' / template.owner / template.title
                manifest = json_file(lib / 'Transfer-Metadata/manifest.json')
                rows = manifest.get(str(template.entry), {}).get('files', [])
                names = {row['file'] for row in rows}
                if (set(manifest) != {str(template.entry)}
                        or names != set(targets) | set(retained) or len(names) != len(rows)
                        or {p for p in (lib / 'Saves').rglob('*') if p.is_file()} != {images / name for name in names}
                        or not sg.backup_ready(recovered, template.owner, template.title, template.entry)):
                    raise LabError('The restoration package does not match the expected files.')
                for row in rows:
                    name = row['file']
                    if name in retained and row['sha256'] != sg.backup_digest(session / 'orig' / name):
                        raise LabError('An original image changed during preparation.')
                    sg.log(f'Package: {name} ({row["size"]:,} bytes).')
                for name in targets:
                    verify_image(images / name, session / 'orig' / name, payload, account, work)
                sg.log(f'Verified {len(prepared["vehicles"])} vehicles in {", ".join(sg.inner_name(n) for n in targets)}.')
                yield
            finally:
                sg.remember_recovery(None)
                sg.STATE.update(session=None, slots=[], readyToUpload=False)
