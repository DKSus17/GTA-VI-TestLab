# Synthetic fixtures adapted from Save Garage v1.48.0 tests.
# Copyright (C) 2026 NotHGM and Save Garage contributors. GNU GPL v3.
# See upstream/LICENSE and upstream/NOTICE.

import json
import struct

from lab import fl, garage, sg

import compendium
import vehicles_compendium

money = sg.money


GROUP_KEYS = {'int32': '$0x085ee24c', 'float': '$0x0d49085d', 'bool': '$0x77096582', 'u8': '$0x456ae73c',
              'int16': '$0xa17a2c2b', 'u32': '$0x40ee3695', 'int64': '$0x97232209'}


def container(sections):
    """JSAV bytes from [(section hash, section text)], in that order, padded to 16 bytes."""
    head = bytearray(b'JSAV' + struct.pack('<III', 3, len(sections), 0) + b'\0' * (20 * len(sections)))
    entries = []
    for h, text in sections:
        entries.append([h, 1, 0, len(head), len(text)])
        head += text
    out = bytearray(head)
    for i, e in enumerate(entries):
        struct.pack_into('<IIIII', out, 16 + 20 * i, *e)
    out += b'\0' * ((-len(out)) % 16)
    return bytes(out)


def code_section(sec_hash, payload):
    """A code-block section {"$0x7a47cb05": {"$0x<hash>": payload}} as compact JSON bytes."""
    return json.dumps({fl.CODE: {fl.key(sec_hash): payload}}, separators=(',', ':')).encode()


def _tok(kind, v):
    if kind == 'bool':
        return 'true' if v else 'false'
    if kind == 'float':
        return '%.6f' % v
    return '%d' % v


def stats_section(rows):
    """Stats section 0635cbd9 from [(kind, base, qualifier or 0, owner, value)]; names or hashes as in featurelib."""
    bases, quals, owners = [], [0], []
    idx = {}

    def index(table, x):
        h = fl.h(x) if x else 0
        if (id(table), h) not in idx:
            idx[(id(table), h)] = len(table)
            table.append(h)
        return idx[(id(table), h)]
    idx[(id(quals), 0)] = 0
    groups = {}
    for kind, base, qual, owner, value in rows:
        g = groups.setdefault(kind, ([], [], [], []))
        g[0].append(index(bases, base))
        g[1].append(index(quals, qual))
        g[2].append(index(owners, owner))
        g[3].append(_tok(kind, value))
    parts = []
    for kind, (b, q, o, v) in groups.items():
        parts.append('"%s":{"$0x92f37a48":[%s],"$0x4d20ff5b":[%s],"$0x46be9d78":[%s],"$0x450ce2f0":[%s]}' % (
            GROUP_KEYS[kind], ','.join(map(str, b)), ','.join(map(str, q)), ','.join(map(str, o)), ','.join(v)))
    parts.append('"$0x50983a95":[%s]' % ','.join(map(str, bases)))
    parts.append('"$0x592f1d24":[%s]' % ','.join(map(str, quals)))
    parts.append('"$0xe93457ea":[%s]' % ','.join(map(str, owners)))
    return ('{"%s":{"$0x0635cbd9":{%s}}}' % (fl.CODE, ','.join(parts))).encode()

MODELS = ('chavosxs', 'comet7', 'cypher')


def empty_garage():
    prop = next(p for p in garage.PROPERTIES.values()
                if p['kind'] == 'garage' and len(p['containers']) == 1
                and p['containers'][0][3] == garage.J('garage_02'))
    container_item, container_slot, container_offset, garage_item, garage_offset = prop['containers'][0]
    root, storage, impound, exclusive, property_guid = range(0x1122334400000001, 0x1122334400000006)
    container_guid = property_guid + container_offset
    rows = [
        (root, 0, garage.J('character'), garage.J('slotid_root'), 1, False),
        (storage, 0, garage.PROPERTY_STORAGE, garage.J('slotid_storage'), 1, False),
        (impound, 0, garage.IMPOUND_STORAGE, garage.J('slotid_storage'), 1, False),
        (exclusive, 0, garage.EXCLUSIVE, garage.J('slotid_storage'), 1, False),
        (property_guid, 1, prop['id'], garage.S_PROPERTY, 1, False),
        (container_guid, 2, container_item, container_slot, 1, False),
        (property_guid + garage_offset, 3, garage_item, garage.S_GARAGE, 1, False),
    ]

    def column(kind, values):
        return {'$content': kind, '$data': list(values)} if kind else list(values)

    main_types = ('int64_array', 'int_array', 'uint_array', 'uint_array', 'int_array', None)
    vehicle_types = ('int64_array', 'int_array', 'uint_array', 'uint_array', 'int_array', None,
                     'int_array', 'int_array', 'int_array', 'int_array', 'int_array', 'int_array',
                     'uint_array', 'int_array', 'int_array', 'int_array', 'int_array', None, 'int_array')
    empty_rows = {key: column(kind, []) for key, kind in zip(garage.MAIN_COLUMNS, main_types, strict=True)}
    inv = {
        garage.K_INV_ID: garage.LUCIA,
        money.K_MAIN: {key: column(kind, values)
                       for key, kind, values in zip(garage.MAIN_COLUMNS, main_types, zip(*rows), strict=True)},
        garage.K_VEH: {key: column(kind, []) for key, kind in zip(garage.VEH_COLUMNS, vehicle_types, strict=True)},
        **{key: empty_rows for key in money.K_SUBLISTS[1:]},
        money.K_ITEMS: column('int_array', ((i << 4) | 1 for i in range(len(rows)))),
        money.K_PARENTS: column('int64_array', [root, storage, property_guid, container_guid]),
    }
    stats = json.loads(stats_section([('int32', 'propertiesowned', 0, fl.STORY, 1),
                                     ('int64', 'cash', 0, fl.STORY, 1)]))
    cash = stats[fl.CODE][fl.key(fl.STATS)]['$0x97232209']
    cash.update({key: column('int64_array' if key == '$0x450ce2f0' else 'int_array', values)
                 for key, values in cash.items()})
    data = container([
        (money.SEC_INV, code_section(money.SEC_INV, {garage.K_INVS: [inv]})),
        (garage.SEC_VEH, code_section(garage.SEC_VEH, {garage.K_RECORDS: []})),
        (fl.STATS, json.dumps(stats, separators=(',', ':')).encode()),
        (money.SEC_LEDGER, b'{}'),
        (compendium.SEC, code_section(compendium.SEC, {compendium.K_LIST: [{
            compendium.K_TYPE: compendium.T_VEHICLES,
            compendium.K_NAMES: column('uint_array', map(vehicles_compendium.key_of, MODELS)),
            compendium.K_FLAGS: column('uint_array', [1] * len(MODELS)),
        }]})),
    ]).rstrip(b'\0') + b']\r\n}'
    return data + money.jsav_padding(len(data))
