#!/usr/bin/env python3
"""Check full application coverage in changed or explicitly named SW18AB releases."""
import argparse
from pathlib import Path
import subprocess
import sys

from update_firmware_catalog import ROOT, validate_hex

RELEASES = Path('SerialWombat18A_18B/releases')


def changed_release_files(root, base, head):
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.PIPE)

    if set(base) == {'0'}:
        # A new branch has no 'before' commit. Compare all its changes with main,
        # rather than treating every historical release as newly checked in.
        try:
            base = git('merge-base', 'refs/remotes/origin/main', head).decode().strip()
        except subprocess.CalledProcessError:
            base = head
        if base == head:
            try:
                base = git('rev-parse', head + '^').decode().strip()
            except subprocess.CalledProcessError:
                base = None
    options = ['--name-only', '--diff-filter=ACMRT', '-z']
    if base is None:
        names = git('diff-tree', '--root', '--no-commit-id', '-r', *options, head, '--', RELEASES.as_posix())
    else:
        names = git('diff', *options, base, head, '--', RELEASES.as_posix())
    return [root / name.decode('utf-8') for name in names.split(b'\0') if name and
            Path(name.decode('utf-8')).suffix.lower() == '.hex']


def check_files(paths):
    failures = []
    for path in paths:
        try:
            validate_hex(path.read_bytes(), 'SW18AB', require_complete_application=True)
            print(f'Validated complete SW18AB application: {path}')
        except (OSError, UnicodeError, ValueError) as error:
            failures.append(f'{path}: {error}')
    if failures:
        raise ValueError('\n'.join(failures))
    if not paths:
        print('No added or modified SW18AB release HEX files to check.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='*', type=Path, help='Release HEX files to check locally')
    parser.add_argument('--base', help='Commit before the push, or PR base commit')
    parser.add_argument('--head', help='Commit checked out by the workflow')
    args = parser.parse_args()
    if bool(args.base) != bool(args.head) or (args.files and args.base) or not (args.files or args.base):
        parser.error('Provide HEX filenames, or both --base and --head')
    try:
        paths = changed_release_files(ROOT, args.base, args.head) if args.base else args.files
        check_files(paths)
    except (ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
