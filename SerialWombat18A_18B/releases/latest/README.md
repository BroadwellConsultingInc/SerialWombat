# Latest Serial Wombat 18AB firmware

`SW18AB_V226_CRC_0x80C6_32966.hex` is a byte-for-byte copy of the published
2.2.6 image in `../V226`. The standard image includes the publicly selectable
modes enabled by that release's `swFeatureEnable.h` (see [comparison](pin-modes.md)).
Internal controlled-pin, DMA/analog throughput, and frame-debug modes are not
presented as ordinary user choices. This is one standard image, rather than the
eight smaller SW8B images.

WombatPanel reads [firmware-catalog.json](firmware-catalog.json) for an SW18AB
connection. Catalog chip identity and SHA-256 are checked before the existing
18AB file loader processes the image. The loader retains its own application
crop, CRC, and marker handling; catalog publishing does not modify the HEX.

## Maintaining the catalog

Review the mode lists against the exact configuration used to build each image.
Add mode/image definitions if new offerings are introduced, then run from the
repository root (substitute the new release filename and version):

```sh
python3 tools/update_firmware_catalog.py --chip SW18AB --update-from SerialWombat18A_18B/releases/V226 --image-file SW18AB_V226_CRC_0x80C6_32966.hex --version 2.2.6
python3 tools/update_firmware_catalog.py --all
```

The script refreshes versions, SHA-256 hashes, filenames, and the readable table.
Pin-mode lists are explicitly reviewed metadata and are never inferred from
filenames. It validates PIC24 Intel HEX addressing independently of the SW8B
and SW8C layouts. Commit the images and catalog together, and merge this directory
before distributing the WombatPanel update.

The catalog uses schema version 1, matching the SW8B catalog. Its `chip` is
`SW18AB`; modes use the protocol IDs in `SerialWombatCommon/pinModes.h`.
