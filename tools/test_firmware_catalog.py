"""Checks for multi-chip catalog validation and flash addressing."""
import copy
import hashlib
import unittest
from update_firmware_catalog import validate, validate_hex


def record(address, kind, payload=b''):
    raw = bytes([len(payload), address >> 8, address & 255, kind]) + payload
    return ':' + (raw + bytes([-sum(raw) & 255])).hex().upper() + '\n'


def image(address=0, payload=b'\x01\x02\x03\x04'):
    return (record(0, 4, (address >> 16).to_bytes(2, 'big')) +
            record(address & 65535, 0, payload) + record(0, 1)).encode()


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
        data = image(0x8000)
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


if __name__ == '__main__':
    unittest.main()
