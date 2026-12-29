#!/usr/bin/env python3
"""Validate or refresh chip-specific latest catalogs, images, and pin-mode tables.

Pin-mode lists are release metadata: review them against the configuration used
for each image before publishing. This tool never guesses modes from filenames.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {'SW8B': 'SerialWombat8B', 'SW8C': 'SerialWombat8C', 'SW18AB': 'SerialWombat18A_18B'}
SW18AB_APPLICATION_START = 0x8000
SW18AB_APPLICATION_END = 0x40000  # Exclusive Intel HEX byte address, not PIC24 program address.


def validate_hex(data, chip='SW8B', require_complete_application=False):
    eof = False
    address_base = 0
    data_bytes = 0
    application_bytes = 0
    coverage = bytearray(SW18AB_APPLICATION_END - SW18AB_APPLICATION_START) if (
        chip == 'SW18AB' and require_complete_application) else None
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
            if chip == 'SW18AB':
                # PIC24 HEX uses two bytes per program address; the published
                # full image includes boot code and configuration words.
                if address + len(payload) > 0x56000:
                    raise ValueError('HEX data outside SW18AB flash/configuration space')
                if 0x8000 <= address < 0x40000:
                    application_bytes += len(payload)
                if coverage is not None:
                    low = max(address, SW18AB_APPLICATION_START)
                    high = min(address + len(payload), SW18AB_APPLICATION_END)
                    if low < high:
                        coverage[low - SW18AB_APPLICATION_START:high - SW18AB_APPLICATION_START] = b'\x01' * (high - low)
            else:
                if address >= 0x08000000:
                    address -= 0x08000000
                limit = 0x4000 if chip == 'SW8B' else 0xEC00
                if address < 0 or address + len(payload) > limit:
                    raise ValueError(f'HEX data outside {chip} application flash')
                application_bytes += len(payload)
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
    if not eof or not data_bytes or not application_bytes:
        raise ValueError('HEX file is empty, missing EOF, or has no application data')
    if coverage is not None and (first_missing := coverage.find(0)) != -1:
        next_defined = coverage.find(1, first_missing)
        gap_end = len(coverage) if next_defined == -1 else next_defined
        raise ValueError(
            f"SW18AB application space is not explicitly defined: {coverage.count(0)} missing bytes "
            f"in 0x{SW18AB_APPLICATION_START:05X}..0x{SW18AB_APPLICATION_END - 1:05X}; "
            f"first gap 0x{SW18AB_APPLICATION_START + first_missing:05X}.."
            f"0x{SW18AB_APPLICATION_START + gap_end - 1:05X}. "
            "Run the release padding utility before publishing, then refresh the catalog hash.")


def validate(catalog, files, expected_chip=None):
    if (catalog['schemaVersion'] != 1 or catalog['chip'] not in TARGETS or
            (expected_chip is not None and catalog['chip'] != expected_chip)):
        raise ValueError('Unsupported catalog')
    if not catalog.get('pinModes') or not isinstance(catalog.get('images'), list):
        raise ValueError('Missing mode definitions or image list')
    modes = catalog['pinModes']
    ids = {p['id'] for p in modes}
    if len(ids) != len(modes) or any(not 0 <= i <= 255 for i in ids):
        raise ValueError('Duplicate or invalid pin-mode IDs')
    images = catalog['images']
    if len({i['id'] for i in images}) != len(images):
        raise ValueError('Duplicate image IDs')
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
        actual_hash = hashlib.sha256(data).hexdigest()
        if actual_hash != image['sha256']:
            raise ValueError(
                f"Hash mismatch: {image['file']}. "
                f"Catalog SHA-256: {image['sha256']}; file SHA-256: {actual_hash}. "
                "If the HEX change is intentional, refresh the catalog and commit both files: "
                f"python tools/update_firmware_catalog.py --chip {catalog['chip']} --refresh-hashes")
        validate_hex(data, catalog['chip'], require_complete_application=True)


def mode_table(catalog):
    images = catalog['images']
    chip = catalog['chip']
    if not images:
        return ('# Serial Wombat ' + chip[2:] + ' latest pin modes\n\n'
                'No application images have been published in this catalog yet.\n'
                'Use a local HEX file until a verified application image is added.\n')
    rows = ['# Serial Wombat ' + chip[2:] + ' latest pin modes', '',
            'Generated from `firmware-catalog.json`. A dash means that a pin mode is absent from that prebuilt image.', '',
            '| Pin mode | ' + ' | '.join(i['name'] + ' ' + i['version'] for i in images) + ' |',
            '| --- | ' + ' | '.join('---' for _ in images) + ' |']
    for mode in catalog['pinModes']:
        rows.append('| ' + mode['name'] + ' | ' + ' | '.join('Yes' if mode['id'] in i['pinModes'] else '-' for i in images) + ' |')
    rows += ['', f'Modes absent from every image require a custom build. Combinations must fit in {chip} flash.',
             '', '[Custom firmware build tutorial](' + catalog['customBuildUrl'] + ')', '']
    return '\n'.join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chip', choices=TARGETS, default='SW8B')
    parser.add_argument('--all', action='store_true', help='Validate all three chip catalogs without writing')
    parser.add_argument('--update-from', type=Path, help='Directory containing the new application HEX files')
    parser.add_argument('--version', help='Firmware version of those images, e.g. 2.2.6')
    parser.add_argument('--image-file', help='Explicit source filename for a single-image catalog')
    parser.add_argument('--refresh-hashes', action='store_true',
                        help='Validate existing HEX files and refresh their catalog hashes without changing the images or versions')
    parser.add_argument('--write-table', action='store_true', help='Regenerate the comparison after metadata edits')
    args = parser.parse_args()
    if bool(args.update_from) != bool(args.version):
        parser.error('--update-from and --version must be used together')
    if args.image_file and not args.update_from:
        parser.error('--image-file requires --update-from')
    if args.refresh_hashes and args.update_from:
        parser.error('--refresh-hashes and --update-from cannot be used together')
    if args.all and (args.update_from or args.write_table or args.refresh_hashes):
        parser.error('--all validates without writing')
    for chip in TARGETS if args.all else [args.chip]:
        latest = ROOT / TARGETS[chip] / 'releases/latest'
        catalog_path = latest / 'firmware-catalog.json'
        catalog = json.loads(catalog_path.read_text())
        previous_files = {i['file'] for i in catalog['images']}
        files = {}
        if args.update_from and not catalog['images']:
            raise ValueError('Add reviewed image metadata before publishing a new application')
        if args.image_file and len(catalog['images']) != 1:
            raise ValueError('--image-file requires exactly one catalog image')
        for image in catalog['images']:
            if args.update_from:
                if args.image_file:
                    candidates = [args.update_from / args.image_file]
                elif (args.update_from / image['file']).is_file():
                    candidates = [args.update_from / image['file']]
                else:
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
                data = (latest / image['file']).read_bytes()
            if args.refresh_hashes:
                validate_hex(data, chip, require_complete_application=True)
                image['sha256'] = hashlib.sha256(data).hexdigest()
            files[image['file']] = data
        validate(catalog, files, chip)
        table = mode_table(catalog)
        if not (args.update_from or args.write_table) and (latest / 'pin-modes.md').read_text() != table:
            raise ValueError('Pin-mode table is stale; regenerate with --write-table')
        if args.update_from:
            for filename, data in files.items():
                (latest / filename).write_bytes(data)
            for stale in previous_files - files.keys():
                (latest / stale).unlink(missing_ok=True)
        if args.update_from or args.refresh_hashes:
            catalog_path.write_text(json.dumps(catalog, indent=2) + '\n')
        if args.update_from or args.write_table:
            (latest / 'pin-modes.md').write_text(table)
        print(f"Validated {len(files)} {chip} images, HEX checksums, SHA-256 hashes, and pin-mode metadata.")


if __name__ == '__main__':
    main()
