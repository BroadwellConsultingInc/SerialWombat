# Latest Serial Wombat 8C firmware

This directory provides the SW8C catalog consumed by WombatPanel. No released
SW8C application HEX was found in the repository when this catalog was added,
so `images` is deliberately empty. WombatPanel reports that no prebuilt
applications are published and keeps local HEX loading available.

The committed `SerialWombat8CBoot/obj/SerialWombat8CBoot.hex` is a bootloader,
not an application firmware choice. The ELF named `SerialWombat8CApp.elf` in
that same boot directory also contains bootloader code. Neither is offered for
application flashing. The catalog's mode definitions describe potential SW8C
choices; they do not claim a binary has been published.

## Publishing the application

1. Add a verified application HEX to a versioned release directory.
2. Add an image record to `firmware-catalog.json` with `id` (e.g. `Standard`),
   `name`, `version`, relative `.hex` `file`, `sha256`, and its supported
   `pinModes` IDs. Review the list against the exact build configuration.
3. Refresh and validate using the actual directory, filename, and version:

   ```sh
   python3 tools/update_firmware_catalog.py --chip SW8C --update-from SerialWombat8C/releases/vVERSION --image-file APPLICATION.hex --version VERSION
   python3 tools/update_firmware_catalog.py --all
   ```

   The refresh command computes the SHA-256 hash and regenerates the comparison.
   Image records must exist before refreshing, so publishing an empty catalog
   cannot accidentally turn a bootloader file into a firmware choice.
4. Commit the HEX, catalog, and comparison together. The existing WombatPanel
   selector discovers the new image without another application rebuild.

Application HEX data must fit in offsets `0x0000..0xEBFF`, or the equivalent
`0x08000000` flash alias, matching the SW8C bootloader client's application area.
The bootloader remains responsible for image markers, flash preparation, and
startup configuration. The catalog uses schema version 1 with `chip: SW8C`.
