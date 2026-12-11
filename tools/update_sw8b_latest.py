#!/usr/bin/env python3
"""Validate or refresh the SW8B latest catalog, images, and pin-mode table.

Pin-mode lists are release metadata: review them against the configuration used
for each image before publishing. This tool never guesses modes from filenames.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
LATEST = ROOT / 'SerialWombat8B/releases/latest'
CATALOG = LATEST / 'firmware-catalog.json'


def validate_hex(data):
    eof = False
    address_base = 0
    data_bytes = 0
    for line in data.decode('ascii').splitlines():
        if not line.strip():
            continue
        if eof or not line.startswith(':'):
            raise ValueError('Invalid HEX record or data after EOF')
        record = bytes.fromhex(line[1:])
        if len(record) < 5 or len(record) != record[0] + 5 or sum(record) % 256:
            raise ValueError('Invalid HEX length or checksum')
        kind = record[3]
        payload = record[4:-1]
        if kind == 0:
            address = address_base + int.from_bytes(record[1:3], 'big')
            # SW8B images use offsets within 16 KiB flash, or its 0x08000000 alias.
            if address >= 0x08000000:
                address -= 0x08000000
            if address < 0 or address + len(payload) > 0x4000:
                raise ValueError('HEX data outside SW8B flash')
            data_bytes += len(payload)
        elif kind == 1:
            if payload or record[1:3] != b'\0\0':
                raise ValueError('Invalid EOF record')
            eof = True
        elif kind in (2, 4):
            if len(payload) != 2:
                raise ValueError('Invalid HEX address record')
            address_base = int.from_bytes(payload, 'big') << (4 if kind == 2 else 16)
        elif kind not in (3, 5):
            raise ValueError('Unknown HEX record type')
    if not eof or not data_bytes:
        raise ValueError('HEX file is empty or missing EOF')


def validate(catalog, files):
    if catalog['schemaVersion'] != 1 or catalog['chip'] != 'SW8B':
        raise ValueError('Unsupported catalog')
    modes = catalog['pinModes']
    ids = {p['id'] for p in modes}
    if len(ids) != len(modes) or any(not 0 <= i <= 255 for i in ids):
        raise ValueError('Duplicate or invalid pin-mode IDs')
    images = catalog['images']
    if not images or len({i['id'] for i in images}) != len(images):
        raise ValueError('Missing images or duplicate image IDs')
    if len({i['file'].lower() for i in images}) != len(images):
        raise ValueError('Duplicate filenames')
    for image in images:
        if not re.fullmatch(r'[A-Za-z0-9_.-]+\.hex', image['file']):
            raise ValueError('Invalid image filename')
        if not re.fullmatch(r'\d+\.\d+\.\d+', image['version']):
            raise ValueError('Invalid version')
        if not image['pinModes'] or not set(image['pinModes']) <= ids:
            raise ValueError('Unknown or missing pin modes')
        if len(set(image['pinModes'])) != len(image['pinModes']):
            raise ValueError('Duplicate pin modes')
        data = files[image['file']]
        if hashlib.sha256(data).hexdigest() != image['sha256']:
            raise ValueError('Hash mismatch: ' + image['file'])
        validate_hex(data)


def mode_table(catalog):
    images = catalog['images']
    rows = ['# Serial Wombat 8B latest pin modes', '',
            'Generated from `firmware-catalog.json`. A dash means that a pin mode is absent from that prebuilt image.', '',
            '| Pin mode | ' + ' | '.join(i['name'] + ' ' + i['version'] for i in images) + ' |',
            '| --- | ' + ' | '.join('---' for _ in images) + ' |']
    for mode in catalog['pinModes']:
        rows.append('| ' + mode['name'] + ' | ' + ' | '.join('Yes' if mode['id'] in i['pinModes'] else '-' for i in images) + ' |')
    rows += ['', 'Modes absent from every image require a custom build. Combinations must fit in SW8B flash.',
             '', '[Custom firmware build tutorial](' + catalog['customBuildUrl'] + ')', '']
    return '\n'.join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update-from', type=Path, help='Directory containing a complete set of newly published HEX images')
    parser.add_argument('--version', help='Firmware version of those images, e.g. 2.2.6')
    args = parser.parse_args()
    if bool(args.update_from) != bool(args.version):
        parser.error('--update-from and --version must be used together')
    catalog = json.loads(CATALOG.read_text())
    previous_files = {i['file'] for i in catalog['images']}
    files = {}
    for image in catalog['images']:
        if args.update_from:
            candidates = [p for p in args.update_from.iterdir() if p.is_file() and
                          re.fullmatch(r'.*_' + re.escape(image['id']) + r'(?:\.c)?\.hex', p.name, re.IGNORECASE)]
            if len(candidates) != 1:
                raise ValueError('Expected one HEX file for ' + image['id'])
            path = candidates[0]
            data = path.read_bytes()
            image['file'] = path.name.replace('.c.hex', '.hex')
            image['version'] = args.version
            image['sha256'] = hashlib.sha256(data).hexdigest()
        else:
            data = (LATEST / image['file']).read_bytes()
        files[image['file']] = data
    validate(catalog, files)
    table = mode_table(catalog)
    if args.update_from:
        for filename, data in files.items():
            (LATEST / filename).write_bytes(data)
        for stale in previous_files - files.keys():
            (LATEST / stale).unlink(missing_ok=True)
        CATALOG.write_text(json.dumps(catalog, indent=2) + '\n')
        (LATEST / 'pin-modes.md').write_text(table)
    elif (LATEST / 'pin-modes.md').read_text() != table:
        raise ValueError('Pin-mode table is stale; regenerate with --update-from and --version')
    print(f"Validated {len(files)} SW8B firmware images, HEX checksums, SHA-256 hashes, and pin-mode metadata.")


if __name__ == '__main__':
    main()
