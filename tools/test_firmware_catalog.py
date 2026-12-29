"""Checks for multi-chip catalog validation and flash addressing."""
import copy
from contextlib import redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import update_firmware_catalog as updater
from update_firmware_catalog import validate, validate_hex


def record(address, kind, payload=b''):
    raw = bytes([len(payload), address >> 8, address & 255, kind]) + payload
    return ':' + (raw + bytes([-sum(raw) & 255])).hex().upper() + '\n'


def image(address=0, payload=b'\x01\x02\x03\x04'):
    return (record(0, 4, (address >> 16).to_bytes(2, 'big')) +
            record(address & 65535, 0, payload) + record(0, 1)).encode()


def complete_sw18ab_image(missing=(), reverse=False):
    missing = set(missing)
    records = []
    for start in range(updater.SW18AB_APPLICATION_START, updater.SW18AB_APPLICATION_END, 16):
        run_start = start
        payload = bytearray()
        for address in range(start, start + 16):
            if address in missing:
                if payload:
                    records.append((run_start, bytes(payload)))
                run_start = address + 1
                payload.clear()
            else:
                payload.append(0 if address % 4 == 3 else 255)
        if payload:
            records.append((run_start, bytes(payload)))
    if reverse:
        records.reverse()
    result = []
    upper = None
    for address, payload in records:
        if address >> 16 != upper:
            upper = address >> 16
            result.append(record(0, 4, upper.to_bytes(2, 'big')))
        result.append(record(address & 65535, 0, payload))
    return (''.join(result) + record(0, 1)).encode()


class CatalogTests(unittest.TestCase):
    def test_chip_flash_ranges(self):
        for chip, address in [('SW8B', 0), ('SW8C', 0x0800EBFC), ('SW18AB', 0x8000)]:
            with self.subTest(chip=chip):
                validate_hex(image(address), chip)
        with self.assertRaises(ValueError):
            validate_hex(image(0x4000), 'SW8B')
        with self.assertRaises(ValueError):
            validate_hex(image(0x0800EC00), 'SW8C')
        with self.assertRaises(ValueError):
            validate_hex(image(0x56000), 'SW18AB')

    def test_pic24_full_image(self):
        data = (record(0, 0, b'\x00\x01\x02\x00') +
                record(0x8000, 0, b'\x04\x05\x06\x00') +
                record(0, 4, b'\x00\x05') +
                record(0x5E58, 0, b'\x07\x08\x09\x00') + record(0, 1)).encode()
        validate_hex(data, 'SW18AB')
        with self.assertRaises(ValueError):
            validate_hex(data, 'SW8B')
        with self.assertRaises(ValueError):
            validate_hex(image(0), 'SW18AB')  # Boot-only is not a downloadable application.

    def test_checksums_and_eof(self):
        data = image()
        with self.assertRaises(ValueError):
            validate_hex(data.replace(b'01020304', b'01020305'))
        with self.assertRaises(ValueError):
            validate_hex(data.replace(record(0, 1).encode(), b''))
        with self.assertRaises(ValueError):
            validate_hex(data + record(4, 0, b'\x01').encode())

    def test_catalog_target_and_hash(self):
        data = complete_sw18ab_image()
        catalog = {'schemaVersion': 1, 'chip': 'SW18AB',
                   'pinModes': [{'id': 0, 'name': 'Digital I/O'}],
                   'images': [{'id': 'Standard', 'file': 'SW18AB.hex', 'version': '2.2.6',
                               'pinModes': [0], 'sha256': hashlib.sha256(data).hexdigest()}]}
        validate(catalog, {'SW18AB.hex': data}, 'SW18AB')
        with self.assertRaises(ValueError):
            validate(catalog, {'SW18AB.hex': data}, 'SW8C')
        changed = copy.deepcopy(catalog)
        changed['images'][0]['sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            validate(changed, {'SW18AB.hex': data}, 'SW18AB')

    def test_unpublished_catalog(self):
        validate({'schemaVersion': 1, 'chip': 'SW8C',
                  'pinModes': [{'id': 0, 'name': 'Digital I/O'}], 'images': []}, {}, 'SW8C')

    def make_refresh_fixture(self, root):
        latest = root / 'SerialWombat18A_18B/releases/latest'
        latest.mkdir(parents=True)
        catalog = {'schemaVersion': 1, 'chip': 'SW18AB',
                   'customBuildUrl': 'https://youtu.be/cxfktizCmNE',
                   'pinModes': [{'id': 0, 'name': 'Digital I/O'}],
                   'images': [{'id': name, 'name': name, 'file': name + '.hex',
                               'version': '2.2.6', 'pinModes': [0], 'sha256': '0' * 64}
                              for name in ['Standard', 'Alternative']]}
        # Exercise both line-ending styles: hashes must match exact file bytes.
        data = complete_sw18ab_image()
        (latest / 'Standard.hex').write_bytes(data)
        (latest / 'Alternative.hex').write_bytes(data.replace(b'\n', b'\r\n'))
        (latest / 'firmware-catalog.json').write_text(json.dumps(catalog))
        (latest / 'pin-modes.md').write_text(updater.mode_table(catalog))
        return latest, catalog

    def run_refresh(self, root):
        with patch.object(updater, 'ROOT', root), patch('sys.argv',
                ['update_firmware_catalog.py', '--chip', 'SW18AB', '--refresh-hashes']), redirect_stdout(StringIO()):
            updater.main()

    def test_refresh_hashes_preserves_images_and_release_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            latest, catalog = self.make_refresh_fixture(root)
            original_files = {p.name: p.read_bytes() for p in latest.glob('*.hex')}
            self.run_refresh(root)
            refreshed = json.loads((latest / 'firmware-catalog.json').read_text())
            expected = copy.deepcopy(catalog)
            for entry in expected['images']:
                entry['sha256'] = hashlib.sha256(original_files[entry['file']]).hexdigest()
            self.assertEqual(refreshed, expected)
            self.assertEqual({p.name: p.read_bytes() for p in latest.glob('*.hex')}, original_files)
            validate(refreshed, original_files, 'SW18AB')

    def test_refresh_rejects_corrupt_hex_without_saving_any_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            latest, _ = self.make_refresh_fixture(root)
            catalog_path = latest / 'firmware-catalog.json'
            original_catalog = catalog_path.read_bytes()
            bad = latest / 'Alternative.hex'
            bad.write_bytes(bad.read_bytes().replace(b'FFFFFF00', b'FFFFFE00', 1))
            with self.assertRaisesRegex(ValueError, 'checksum'):
                self.run_refresh(root)
            self.assertEqual(catalog_path.read_bytes(), original_catalog)

    def test_refresh_checks_table_before_saving_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            latest, _ = self.make_refresh_fixture(root)
            catalog_path = latest / 'firmware-catalog.json'
            original_catalog = catalog_path.read_bytes()
            (latest / 'pin-modes.md').write_text('outdated table')
            with self.assertRaisesRegex(ValueError, 'table is stale'):
                self.run_refresh(root)
            self.assertEqual(catalog_path.read_bytes(), original_catalog)

    def test_all_remains_read_only(self):
        with patch('sys.argv', ['update_firmware_catalog.py', '--all', '--refresh-hashes']), redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit) as error:
                updater.main()
            self.assertEqual(error.exception.code, 2)

    def test_complete_application_in_any_record_order(self):
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                validate_hex(complete_sw18ab_image(reverse=reverse), 'SW18AB', require_complete_application=True)

    def test_missing_application_bytes_at_boundaries(self):
        # Include the PIC24 phantom byte at the very end of the application.
        for address in (0x8000, 0xFFFF, 0x10000, 0x3FFFF):
            with self.subTest(address=hex(address)):
                with self.assertRaisesRegex(ValueError, f'1 missing bytes.*first gap 0x{address:05X}..0x{address:05X}'):
                    validate_hex(complete_sw18ab_image(missing=[address]), 'SW18AB', require_complete_application=True)

    def test_duplicate_records_do_not_hide_gaps(self):
        data = complete_sw18ab_image(missing=[0x10000, 0x10001, 0x10002, 0x10003])
        data = data.removesuffix(record(0, 1).encode())
        data += (record(0, 4, b'\x00\x00') + record(0x8000, 0, b'\xFF\xFF\xFF\x00') + record(0, 1)).encode()
        with self.assertRaisesRegex(ValueError, '4 missing bytes'):
            validate_hex(data, 'SW18AB', require_complete_application=True)

    def test_refresh_rejects_unpadded_application_before_saving(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            latest, _ = self.make_refresh_fixture(root)
            catalog_path = latest / 'firmware-catalog.json'
            original_catalog = catalog_path.read_bytes()
            (latest / 'Alternative.hex').write_bytes(image(0x8000))
            with self.assertRaisesRegex(ValueError, 'application space is not explicitly defined'):
                self.run_refresh(root)
            self.assertEqual(catalog_path.read_bytes(), original_catalog)


if __name__ == '__main__':
    unittest.main()
