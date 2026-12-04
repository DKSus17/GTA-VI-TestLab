# Copyright (C) 2026 DKSuspect. GNU GPL v3. See LICENSE.
"""Garage editing for GTA VI Test Lab on the Save Garage 1.48.0 engine.

The engine does the binary work: garage.read describes the save's vehicles and standard garage spots,
garage.apply writes an add, remove or replacement and verifies the result. This module keeps the
pending list and turns it into one engine request, an export and a validation report. It never writes
to the selected save.
"""

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import json
import shutil
import time

import lab


sg = lab.sg
FEATURE = 'garage'


class GarageError(Exception):
    pass


@dataclass(frozen=True)
class Session:
    path: Path
    data: bytes
    digest: str
    model: dict
    properties: dict
    occupied: dict

    @property
    def vehicles(self):
        return self.model['vehicles']

    @property
    def spots(self):
        return self.model['spots']

    def garage_name(self, vehicle):
        if not vehicle.get('spotId'):
            return {'storage': 'Phone', 'impound': 'Impound', 'exclusive': 'Edition garage'}.get(
                vehicle['where'], vehicle['where'].capitalize())
        prop = self.properties.get(vehicle['property'])
        return prop['label'] if prop else 'Garage'

    def spot_name(self, vehicle):
        if vehicle.get('spot') is None:
            return ''
        return 'Spot %d of %d' % (vehicle['spot'] + 1, self.capacity(vehicle['property']))

    def capacity(self, pid):
        prop = self.properties.get(pid)
        return max((int(g['garage'].split('_')[-1]) for g in prop['garages']), default=0) if prop else 0


def standard(prop):
    return prop is not None and prop['kind'] == 'garage'


def load(path):
    data = lab.read_payload(path)
    model = lab.garage.read(data)
    if model.get('problem'):
        raise GarageError('The Garage section cannot read this save (%s).' % model['problem'])
    properties = {p['id']: p for p in model['properties']}
    occupied = {v['spotId']: v for v in model['vehicles'] if v.get('spotId')}
    return Session(path, data, hashlib.sha256(data).hexdigest(), model, properties, occupied)


def vehicle_key(vehicle):
    return vehicle['spotId'] or 'guid:' + vehicle['guid']


def variants(session):
    models = (entry for entry in session.model.get('catalogue', [])
              if not entry['special'] and not entry['noRecord']
              and entry['tag'] not in ('garage_unseen', 'edition'))
    return sorted(models, key=lambda entry: entry['label'].casefold())


def free_spots(session, spot_id=None):
    """Free spots for vehicle additions: a standard garage the save owns, never a parking spot or 40-car edit."""
    out = []
    for spot in session.spots:
        if not spot['free'] or spot['experimental'] or not standard(session.properties.get(spot['property'])):
            continue
        if spot_id is not None and spot['id'] != spot_id:
            continue
        out.append(spot)
    return out


def spots_by_garage(session):
    groups = {}
    for spot in session.spots:
        groups.setdefault(spot['property'], []).append(spot)
    return groups


@dataclass
class Plan:
    session: Session
    ops: list = field(default_factory=list)
    _preview: bytes | None = None
    _log: list = field(default_factory=list)

    def changed(self):
        self._preview = None
        self._log = []

    def add(self, variant, spot_id=None):
        taken = {op['spot'] for op in self.ops if op['kind'] in ('add', 'replace') and op['spot']}
        choices = [s for s in free_spots(self.session) if s['id'] not in taken]
        if spot_id is None:
            if not choices:
                raise GarageError('There is no free standard garage spot left for this variant.')
            spot_id = choices[0]['id']
        elif spot_id in taken:
            raise GarageError('Another pending change already uses that spot.')
        elif spot_id not in {s['id'] for s in free_spots(self.session)}:
            raise GarageError('That spot is not a free standard garage spot.')
        self.ops.append({'kind': 'add', 'variant': variant, 'spot': spot_id,
                         'label': '%s → %s' % (variant['label'], self.spot_label(spot_id))})
        self.changed()

    def remove(self, vehicle):
        if any(op['kind'] == 'remove' and op['key'] == vehicle_key(vehicle) for op in self.ops):
            return
        self.ops = [op for op in self.ops if not (op['kind'] in ('add', 'replace') and op['spot'] == vehicle.get('spotId'))]
        self.ops.append({'kind': 'remove', 'key': vehicle_key(vehicle), 'vehicle': vehicle,
                         'label': 'Remove %s' % vehicle['label']})
        self.changed()

    def replace(self, vehicle, variant):
        spot_id = vehicle.get('spotId')
        if (vehicle['where'] != 'garage' or not standard(self.session.properties.get(vehicle.get('property')))
                or not any(spot['id'] == spot_id and not spot['experimental'] for spot in self.session.spots)):
            raise GarageError('Only a car parked in a standard garage spot can be replaced.')
        key = vehicle_key(vehicle)
        self.ops = [op for op in self.ops if op.get('spot') != spot_id and op.get('key') != key]
        self.ops.append({'kind': 'replace', 'key': key, 'vehicle': vehicle, 'variant': variant,
                         'spot': spot_id,
                         'label': '%s → %s' % (vehicle['label'], variant['label'])})
        self.changed()

    def undo(self):
        if self.ops:
            self.ops.pop()
            self.changed()

    def clear(self):
        self.ops.clear()
        self.changed()

    def spot_label(self, spot_id):
        for spot in self.session.spots:
            if spot['id'] == spot_id:
                return '%s, spot %d' % (spot['label'], spot['index'] + 1)
        return spot_id

    def request(self):
        adds, removes, replaces = [], [], []
        for op in self.ops:
            if op['kind'] == 'add':
                adds.append({'model': op['variant']['model'], 'spot': op['spot']})
            elif op['kind'] == 'replace':
                replaces.append({'key': op['key'], 'model': op['variant']['model']})
            else:
                removes.append(op['key'])
        if not self.ops:
            return None
        return {'add': adds, 'remove': removes, 'replace': replaces,
                'autosave': self.session.path.name == 'memory.dat'}

    def counts(self):
        return {kind: sum(1 for op in self.ops if op['kind'] == kind) for kind in ('add', 'replace', 'remove')}

    def preview(self):
        choice = self.request()
        if choice is None:
            return self.session.data, []
        if self._preview is None:
            try:
                out, log = lab.garage.apply(self.session.data, choice)
                out = sg.money.repad(out)
            except lab.sg.Fail as exc:
                raise GarageError(str(exc)) from exc
            except lab.fl.FeatureError as exc:
                raise GarageError(_explain(exc)) from exc
            except sg.money.SaveError as exc:
                raise GarageError('The save layout is incompatible with this garage edit.') from exc
            self._check(out)
            self._preview, self._log = out, log
        return self._preview, self._log

    def _check(self, out):
        try:
            sg.validate_recovery(out)
            model = lab.garage.read(out)
        except (lab.sg.Fail, ValueError) as exc:
            raise GarageError('The edited save did not pass validation: %s' % exc) from exc
        if model.get('problem'):
            raise GarageError('The edited save has an invalid Garage section (%s).' % model['problem'])
        keys = {vehicle_key(v) for v in model['vehicles']}
        occupied = {v['spotId']: v for v in model['vehicles'] if v.get('spotId')}
        for op in self.ops:
            if op['kind'] == 'remove' and op['key'] in keys:
                raise GarageError('A removed vehicle is still present. Nothing was written.')
            if op['kind'] in ('add', 'replace'):
                spot = next((s for s in model['spots'] if s['id'] == op['spot']), None)
                car = occupied.get(op['spot'])
                if spot is None or spot['free'] or car is None or car['model'] != op['variant']['model']:
                    raise GarageError('A pending vehicle is not in its spot. Nothing was written.')

    def summary(self):
        counts = self.counts()
        free = len(free_spots(self.session))
        return {'counts': counts, 'free': free, 'needed': counts['add'], 'left': free - counts['add'],
                'vehicles': len(self.session.vehicles) - counts['remove'] + counts['add'],
                'ops': list(self.ops)}


def _explain(exc):
    code = str(exc)
    return {
        'no_free_spot': 'There is no free standard garage spot left.',
        'bad_spot': 'The chosen spot is not a free spot in a standard garage.',
        'spot_taken': 'That spot already has a pending change.',
        'not_owned': 'The save does not own that garage.',
        'experimental_only': 'This action needs Experimental.',
        'record_shared': 'A vehicle record is shared, so that car cannot be removed safely.',
        'vehicle_active': 'That is the personal vehicle the game tracks; leave it in place.',
        'remove_unsupported': 'The vehicle has a part layout the editor cannot remove.',
        'model_not_garageable': 'The game has no way to own that model in story mode.',
        'item_limit': 'The save has no room for the extra inventory items.',
        'vehicle_limit': 'The save has reached its vehicle limit.',
        'autosave_too_big': 'The edited save exceeds the autosave slot size.',
        'verify_failed': 'The engine could not verify the edited save, so nothing was written.',
    }.get(code, code)


def export(plan, payload):
    """Back up the selected save, write the edited copy beside a report, and return its paths."""
    stamp = time.strftime('%Y%m%d-%H%M%S') + '-' + str(time.time_ns() % 1000000)
    root = lab.DATA / 'garage'
    backup = root / 'backups' / stamp
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(plan.session.path, backup / plan.session.path.name)
    (backup / 'SHA256.txt').write_text(
        '%s  %s\n' % (plan.session.digest, plan.session.path.name), encoding='utf-8')
    output = root / stamp
    output.mkdir(parents=True, exist_ok=True)
    target = output / plan.session.path.name
    target.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    report = {'source': plan.session.path.name, 'sourceSha256': plan.session.digest,
              'output': target.name, 'outputSha256': digest, 'bytes': len(payload),
              'backup': backup.name, 'changes': [dict(op, variant=op.get('variant', {}).get('label'))
                                                 for op in plan.ops],
              'vehicles': len(lab.garage.read(payload)['vehicles'])}
    (output / 'validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n',
                                            encoding='utf-8')
    return {'path': target, 'dir': output, 'backup': backup, 'sha256': digest, 'bytes': len(payload)}
