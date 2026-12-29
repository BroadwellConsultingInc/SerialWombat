# Latest Serial Wombat 8B firmware

For the complete publishing checklist and an explanation of every workflow check,
see the [firmware release guide](../../../FIRMWARE_RELEASE_GUIDE.md).

This directory contains the latest published prebuilt images for SW8B chips.
The initial catalog contains the eight **2.2.6** images copied byte-for-byte from
`../v226`. The IR image's `.c.hex` filename is normalized to `.hex` here.

[Pin-mode comparison](pin-modes.md) lists the modes in each image.
[firmware-catalog.json](firmware-catalog.json) is the machine-readable source
used by WombatPanel's **Tools > Download New Firmware** selector. Modes supported
by custom builds are listed even when no prebuilt image includes them.

[Create a custom firmware image](https://youtu.be/cxfktizCmNE) when the required
combination is unavailable. The selected combination must fit in SW8B flash.
The catalog describes pin-mode availability; optional features within a mode
(e.g. individual input-processing or feedback-control functions) can vary by image.
Internal controlled-pin and SW18AB-only modes are not offered as SW8B choices.

## Publishing a new set

1. Build and test the images and place them in their versioned release directory.
2. Review each image's `pinModes` in `firmware-catalog.json` against the exact
   feature configuration used to build it. IDs come from `SerialWombatCommon/pinModes.h`.
   Update `pinModes` definitions or add/remove image records when the offerings change.
3. From the repository root, refresh the files, versions, hashes, and comparison:

   ```sh
   python3 tools/update_sw8b_latest.py --update-from SerialWombat8B/releases/v226 --version 2.2.6
   ```

   Substitute the new directory and version. The source directory must contain
   one HEX per catalog image ID (e.g. a name ending in `_Default.hex`). Pin-mode
   lists are preserved for review; this script does not infer capabilities from
   filenames or from the current development header.
4. Run `python3 tools/update_sw8b_latest.py` to validate without writing files.
5. Commit the catalog, HEX files, and generated comparison together. WombatPanel
   reads the catalog from `main`; publish this directory before shipping the
   WombatPanel selector. No application update is needed for subsequent catalog changes.

## Catalog format (schema version 1)

- `chip`: `SW8B`.
- `customBuildUrl`: HTTPS YouTube tutorial URL.
- `pinModes`: all user-selectable SW8B mode definitions (`id`, `name`), including
  custom-only modes. IDs are stable protocol numbers, not display positions.
- `images`: `id`, `name`, `version`, relative `.hex` `file`, lowercase `sha256`,
  and the supported `pinModes` ID list. Each image has its own version, so manually
  maintained catalogs may contain images from different firmware versions.

The client enables an image only if it contains every requested mode. It verifies
the downloaded bytes against `sha256` before starting the existing bootloader.
