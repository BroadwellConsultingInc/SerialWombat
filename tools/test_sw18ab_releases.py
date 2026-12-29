"""Integration tests for checking only the SW18AB release files being published."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest

from check_sw18ab_releases import changed_release_files, check_files
from test_firmware_catalog import complete_sw18ab_image, image


class ChangedReleaseTests(unittest.TestCase):
    def git(self, root, *args):
        return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.PIPE).decode().strip()

    def commit(self, root):
        self.git(root, 'add', '--all')
        self.git(root, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                 'commit', '-qm', 'Fixture change')
        return self.git(root, 'rev-parse', 'HEAD')

    def repository(self, directory):
        root = Path(directory)
        self.git(root, 'init', '-q', '-b', 'main')
        old = root / 'SerialWombat18A_18B/releases/Legacy.hex'
        old.parent.mkdir(parents=True)
        old.write_bytes(image(0x8000))
        return root, old, self.commit(root)

    def test_new_release_checked_without_rejecting_untouched_legacy(self):
        with tempfile.TemporaryDirectory() as directory:
            root, _, base = self.repository(directory)
            new = root / 'SerialWombat18A_18B/releases/Vtest/Test Image.hex'
            new.parent.mkdir()
            new.write_bytes(complete_sw18ab_image())
            head = self.commit(root)
            paths = changed_release_files(root, base, head)
            self.assertEqual(paths, [new])
            with redirect_stdout(StringIO()):
                check_files(paths)
            (root / 'unrelated.txt').write_text('Other files are outside this check.')
            next_head = self.commit(root)
            self.assertEqual(changed_release_files(root, head, next_head), [])

    def test_editing_sparse_historical_release_requires_padding(self):
        with tempfile.TemporaryDirectory() as directory:
            root, old, base = self.repository(directory)
            old.write_bytes(image(0x8000, b'\x01\x02\x05\x06'))
            head = self.commit(root)
            self.assertEqual(changed_release_files(root, base, head), [old])
            with self.assertRaisesRegex(ValueError, 'application space is not explicitly defined'):
                check_files([old])

    def test_new_branch_checks_all_changes_since_main(self):
        with tempfile.TemporaryDirectory() as directory:
            root, _, base = self.repository(directory)
            self.git(root, 'update-ref', 'refs/remotes/origin/main', base)
            self.git(root, 'switch', '-qc', 'feature')
            new = root / 'SerialWombat18A_18B/releases/New.hex'
            new.write_bytes(complete_sw18ab_image())
            self.commit(root)
            (root / 'unrelated.txt').write_text('A second commit does not hide the new image.')
            head = self.commit(root)
            self.assertEqual(changed_release_files(root, '0' * 40, head), [new])

    def test_deletions_skipped_and_renamed_hex_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root, old, _ = self.repository(directory)
            new = root / 'SerialWombat18A_18B/releases/Original.hex'
            new.write_bytes(complete_sw18ab_image())
            base = self.commit(root)
            renamed = new.with_name('Renamed.hex')
            new.rename(renamed)
            old.unlink()
            head = self.commit(root)
            self.assertEqual(changed_release_files(root, base, head), [renamed])

    def test_initial_commit_does_not_turn_commit_id_into_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            root, old, head = self.repository(directory)
            self.assertEqual(changed_release_files(root, '0' * 40, head), [old])


if __name__ == '__main__':
    unittest.main()
