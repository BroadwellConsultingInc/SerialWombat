# Publishing Serial Wombat firmware releases

This guide covers new SW8B and SW18AB firmware versions, corrections to existing
HEX files, and the GitHub **Firmware catalogs** check used by WombatPanel's
firmware selector.

Commands below are intended for a PowerShell terminal opened at the root of the
`SerialWombat` repository. They use the Windows Python launcher, `py -3`.
On Linux or macOS, replace `py -3` with `python3`.
The example version is **2.2.7**; substitute your actual version and filenames.

## What GitHub checks

The workflow is `.github/workflows/sw8b-catalog.yml`. It runs on pushes and pull
requests affecting any of these paths:

- `SerialWombat8B/releases/latest/**`
- `SerialWombat8C/releases/latest/**`
- `SerialWombat18A_18B/releases/**` (both versioned releases and `latest`)
- `tools/**`, `.gitattributes`, or the workflow itself

GitHub accepts the pushed commit and then runs this check. A red check means
validation failed; it does not mean GitHub rejected the file upload. A repository
rule may require a successful check before allowing a pull request to merge.
The workflow reads the files and reports problems. It does not pad, repair,
refresh, commit, or publish firmware on your behalf.

### 1. Explicit SW18AB application coverage

For added, modified, copied, or renamed `.hex` files under
`SerialWombat18A_18B/releases`, the workflow requires the entire application area
to be present in data records:

| Address convention | Required application range |
| --- | --- |
| Intel HEX byte addresses | `0x08000` through `0x3FFFF`, inclusive |
| Exclusive end address used by the checker | `0x40000` |
| Number of explicitly defined HEX bytes | `0x38000` = 229,376 |
| Corresponding PIC24 program address range | `0x04000` through `0x1FFFF` |

The checker examines the addresses actually represented by each data record.
A file does not pass merely because its first and last records bracket the
application, or because its total data length is large enough. Every byte must
be explicitly defined, including the serialized PIC24 phantom bytes. Data
records may be out of order; repeated records do not fill a gap elsewhere.
Data outside the application region cannot substitute for missing application
bytes.

If coverage is missing, the error gives the number of missing bytes and the
first missing address range. Run your existing padding utility before publishing.
For PIC24, an erased 24-bit program word is normally represented in Intel HEX
as `FF FF FF 00`; use the utility's appropriate PIC24 format rather than replacing
code with arbitrary fill bytes.

This is an **address-coverage** test. It cannot infer which locations are unused,
prove that every unused location has the intended fill value, or verify that
firmware executes correctly. It does not calculate the firmware's application
CRC or decide whether a filename's CRC field is correct.

The `latest` SW18AB image is checked for full coverage on every catalog run,
even if the commit only changes another catalog or a tool. Versioned historical
HEX files are checked when they are added or changed. Untouched old sparse
releases do not block unrelated commits; editing one requires padding it.
Deleted files are skipped. The workflow fetches commit history to find changed
files; new branches are compared against their common ancestor with `main`.

### 2. All three latest catalogs

The workflow then runs:

```powershell
py -3 tools/update_firmware_catalog.py --all
```

For SW8B, SW8C, and SW18AB, it checks the catalog in that chip's `releases/latest`
directory. The checks include:

- Schema version is `1`, and the catalog's `chip` matches its directory/target.
- Mode definitions exist; their protocol IDs are unique and between 0 and 255.
- The image list exists. An empty list is permitted for a chip whose application
  images have not been published, such as the initial SW8C catalog.
- Image IDs and filenames are unique. Filenames use letters, numbers,
  underscores, hyphens, and dots and end with `.hex`.
- Versions use three numeric components, such as `2.2.7`.
- Each image names at least one pin mode, has no repeated mode IDs, and refers
  only to IDs defined in the same catalog.
- Every referenced HEX file exists, and its **exact file bytes** match the
  catalog's SHA-256 hash.
- The generated `pin-modes.md` comparison matches the catalog metadata.

Pin-mode lists are reviewed release metadata. The workflow does **not** compare
them automatically with `swFeatureEnable.h` or interrogate a physical chip.
You must confirm them against the exact configuration used for each build.

SHA-256 covers the complete HEX text file, not just decoded program instructions.
Changes to padding, record order, or line endings can change the hash. The
repository's `.gitattributes` preserves exact bytes for HEX files in `latest`
when checking out or committing on Windows. WombatPanel checks the downloaded
file against the same catalog hash.

### 3. HEX syntax, checksums, and chip address ranges

Both the changed-release check and catalog validation check HEX records:

- Records start with `:` and have the declared byte length.
- Each Intel HEX record checksum is correct.
- The file contains data and an EOF record, with no records after EOF.
- Extended segment and linear address records have two-byte payloads and are
  applied when determining each data record's absolute address.
- Data, EOF, extended-address, and start-address record types are supported;
  unknown record types are rejected.
- Image addresses fit the selected target:

| Target | Allowed data addresses |
| --- | --- |
| SW8B | Offsets `0x0000..0x3FFF`, or the equivalent `0x08000000` flash alias |
| SW8C | Offsets `0x0000..0xEBFF`, or the equivalent `0x08000000` flash alias |
| SW18AB | HEX byte addresses below `0x56000`, including the full-image boot and configuration regions |

An SW18AB application must also satisfy the full-coverage requirement above.
The checker allows boot/configuration records outside that application region;
it does not require every address in those other regions to be present.
SW8B/SW8C images are not required to explicitly fill every allowed address.

### 4. Validator regression tests

Finally, GitHub runs:

```powershell
py -3 -m unittest discover -s tools -p 'test_*.py'
```

These tests exercise checksums, EOF, flash bounds, target identity, hash
refreshing, preservation of firmware bytes and release metadata, rejection of
incomplete SW18AB applications, missing bytes at address boundaries, duplicate
and out-of-order records, and changed-file selection across commits and branches.
These are software checks; continue your normal firmware hardware tests before
publishing.

## Creating a new SW8B version

1. Build and test the images you intend to publish. Review the pin-mode lists
   against the actual feature configuration for each image.
2. Create the versioned directory, for example:

   ```text
   SerialWombat8B/releases/v227/
   ```

   The current catalog contains these eight image IDs. Typical filenames are:

   | Image ID | Example HEX filename |
   | --- | --- |
   | Default | `SerialWombat8B_227_Default.hex` |
   | FrontPanel | `SerialWombat8B_227_FrontPanel.hex` |
   | TM1637 | `SerialWombat8B_227_TM1637.hex` |
   | Keypad | `SerialWombat8B_227_Keypad.hex` |
   | Communications | `SerialWombat8B_227_Communications.hex` |
   | Ultrasonic | `SerialWombat8B_227_Ultrasonic.hex` |
   | BrushedMotor | `SerialWombat8B_227_BrushedMotor.hex` |
   | IR | `SerialWombat8B_227_IR.hex` |

3. Review `SerialWombat8B/releases/latest/firmware-catalog.json`. Update each
   image's `pinModes` if its features changed. Add definitions/image records for
   new offerings, or remove image records you no longer intend to offer.
   Protocol IDs come from `SerialWombatCommon/pinModes.h`.
4. With the complete new image set in the versioned directory, run:

   ```powershell
   py -3 tools/update_firmware_catalog.py --chip SW8B --update-from SerialWombat8B/releases/v227 --version 2.2.7
   ```

   The script reads the image files, validates them, copies them into `latest`,
   updates filenames/versions/hashes, removes old HEX files referenced by the
   previous catalog when their names are replaced, and regenerates the comparison.
   The source filenames should end in the corresponding image ID, such as
   `_FrontPanel.hex`. The existing `_IR.c.hex` spelling is also recognized and
   normalized to `_IR.hex` in `latest`.
5. Run the preflight commands below, then commit the versioned HEX files,
   `latest` HEX files, updated catalog, and comparison together. Preserve old
   versioned directories so previous firmware remains available.

The complete-set refresh applies one version to all catalog images. If you are
releasing only one variant, copy that file into `latest`, update just its image
record's filename/version/modes, then run `--refresh-hashes --write-table` for
SW8B. Remove an old `latest` HEX only after confirming no image record references
it. This preserves other variants' individual versions.

## Creating a new SW18AB version

1. Build and hardware-test the new firmware.
2. **Run the padding utility.** Ensure all Intel HEX byte addresses
   `0x08000..0x3FFFF` are explicitly represented, including unused space.
3. Save the result in a versioned release directory, for example:

   ```text
   SerialWombat18A_18B/releases/V227/SW18AB_V227.hex
   ```

   `SW18AB_V227.hex` is an example. If your filename includes a CRC, use its
   actual filename in the commands and ensure your release utility generated
   the correct CRC; the workflow does not verify the CRC encoded in the name.
4. Check the versioned image directly before copying it into `latest`:

   ```powershell
   py -3 tools/check_sw18ab_releases.py SerialWombat18A_18B/releases/V227/SW18AB_V227.hex
   ```

5. Review the standard image's `pinModes` in
   `SerialWombat18A_18B/releases/latest/firmware-catalog.json`. Update them if
   the build configuration changed, then refresh the published image:

   ```powershell
   py -3 tools/update_firmware_catalog.py --chip SW18AB --update-from SerialWombat18A_18B/releases/V227 --image-file SW18AB_V227.hex --version 2.2.7
   ```

   This copies the exact supplied file to `latest`, updates its filename,
   version, and hash, removes the previous catalog image when replaced, and
   regenerates `pin-modes.md`. `--image-file` is for a single-image catalog.
6. Run preflight and commit the versioned image, `latest` image, catalog,
   comparison, and any associated source changes together.

## Correcting an existing HEX without changing its version

If you correct padding or intentionally replace an existing image under the
same filename, the catalog hash must be refreshed too. For the corrected SW18AB
V2.2.6 image, for example:

1. Correct the versioned release HEX and the corresponding `latest` copy.
2. Check coverage for both copies:

   ```powershell
   py -3 tools/check_sw18ab_releases.py SerialWombat18A_18B/releases/V226/SW18AB_V226_CRC_0x80C6_32966.hex SerialWombat18A_18B/releases/latest/SW18AB_V226_CRC_0x80C6_32966.hex
   ```

3. Refresh the catalog hash:

   ```powershell
   py -3 tools/update_firmware_catalog.py --chip SW18AB --refresh-hashes
   ```

   This validates the files before saving hashes and preserves the actual HEX
   bytes, filenames, versions, and pin-mode lists. It refuses unpadded SW18AB
   files. Use `--chip SW8B` for an SW8B image correction.
4. If you also edited mode metadata, add `--write-table` to regenerate the
   comparison. Commit the corrected images and catalog together.

Do not edit a SHA-256 hash by hand or remove the integrity check to clear a
failure. The refresh command computes the hash from the exact intended file.

## Preflight and GitHub Desktop/web steps

Run from the repository root:

```powershell
py -3 tools/update_firmware_catalog.py --all
py -3 -m unittest discover -s tools -p 'test_*.py'
```

The first command always checks SW18AB `latest` coverage. Check any new or edited
versioned SW18AB file explicitly as shown above; the workflow will also check it
when you push.

In GitHub Desktop, review the HEX files, catalog JSON, and comparison in the
**Changes** tab. Commit them together, then **Push origin**. On GitHub, open the
commit or pull request and wait for **Firmware catalogs** to pass. Open the
failed step's log if it is red. Merge the release/catalog change before expecting
WombatPanel to discover the new choices from `main`.

Updating the catalog does not require a new WombatPanel build. Normal discovery
uses the catalog on `main`; files that exist only in a branch are not offered by
production WombatPanel.

## Common failures

| Error | Meaning | Action |
| --- | --- | --- |
| `application space is not explicitly defined` | An SW18AB application has holes, even if its record checksums are valid | Run the padding utility, check the resulting HEX, then refresh the hash |
| `Hash mismatch` | The file's exact bytes changed after its catalog hash was recorded | Confirm the change is intentional, run `--refresh-hashes` for that chip, and commit the catalog with the HEX |
| `Invalid HEX length or checksum` | A HEX record is malformed or was edited without updating its checksum | Regenerate/export the HEX correctly; refreshing its hash does not repair it |
| `outside ... flash` | Data lies outside the allowed target address space | Check the target, linker/export settings, and that this is the intended application image |
| `Unknown or missing pin modes` | An image refers to undefined mode IDs or has no modes | Correct the definitions and the image's mode list |
| `Pin-mode table is stale` | Metadata changed without regenerating the comparison | Run the chip's refresh with `--write-table`, or `--write-table` alone when hashes are already correct |
| `Expected one HEX file` | A complete-set refresh could not uniquely match an image ID to a source file | Check source filenames and catalog IDs, or use `--image-file` for a single-image catalog |
