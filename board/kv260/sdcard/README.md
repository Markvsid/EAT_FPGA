# KV260 SD card and first hardware test

The card uses Canonical's Kria Ubuntu Desktop 22.04 image, selected for the
official Kria-PYNQ runtime. The project package is under `EAT_FPGA` on its FAT
boot partition. A directory named `Hello World` on a plain FAT card was only a
placeholder; it did not contain boot software.

## First boot

1. Insert the card in the AMD SK-KV260-G. Connect Ethernet with internet access,
   a display/keyboard or serial console, and the board's specified power supply.
2. Complete the official Ubuntu first-boot/login steps. Keep its default boot
   files intact. The SOM's QSPI boot firmware must be compatible with Ubuntu
   22.04 (AMD recommends the corresponding updated firmware). The card cannot
   update or verify firmware on a board that is not attached to this Mac.
3. For the card prepared on 15 December, cloud-init automatically starts runtime
   setup on its first boot. Keep Ethernet internet access connected. Check
   progress with `sudo tail -f /var/log/eat-fpga-setup.log`; allow roughly
   25 minutes for the vendor installation. No accelerator is programmed until
   you run the smoke test below.
4. To retry setup, or for a payload copied to a different stock card, open a
   terminal on the board and locate the package. The boot partition is
   normally `/boot/firmware`; if it is not mounted there, find the FAT partition
   using `lsblk -f` and mount it before proceeding.
   Install the runtime and copy the project to the Linux filesystem:

   ```sh
   sudo bash /boot/firmware/EAT_FPGA/setup_on_board.sh
   ```

   The first installation downloads AMD/Xilinx Kria-PYNQ and its dependencies
   and may take roughly 25 minutes. The vendor installer configures its standard
   Jupyter environment as well. This step runs ARM software on the KV260; it
   cannot be performed by copying Mac Python packages onto the SD card.
5. Once setup completes, if a stock accelerator application is loaded, unload it with
   `sudo xmutil unloadapp`. Then run:

   ```sh
   sudo eat-fpga-smoke
   ```

   This programs the archived overlay, checks ABI/numeric version, loads and arms
   HAR Quality, streams the saved input and checks six exact integer logits,
   twice. It includes explicit timeouts. Then try all six frozen cases:

   ```sh
   sudo eat-fpga-smoke --all
   ```

Results are written to `/var/tmp/eat-fpga-board-results.json` only after successful
hardware comparisons. Copy this file back into a dated research evidence archive.
The Python timing printed during bring-up is not a controlled latency/energy
benchmark. Power instrumentation, full-dataset validation and hardware ablations
are separate experiments.

## What is supplied

- `overlay/`: matching `.bit` and `.hwh`, build record and carrier lookup patch.
  These are the routed **100 MHz** build from commit `395aaba`, based on
  `ed09653`. Newer synthesis-only RTL on main is not silently substituted.
- `models/`: Quality, Balanced and Energy-Saver for HAR and Speech Commands,
  seed 17. Typed binary regions, source export metadata, prequantized inputs,
  exact expected logits and model identities accompany each case.
- `SHA256SUMS.json` and `deployment.json`: integrity and provenance records.
- `run_on_board.py`: new PYNQ/MMIO/DMA bring-up driver. Its real-board execution
  remains unverified until the board test succeeds; preparing this card does not
  establish board correctness.
- `setup_on_board.sh`: repeatable on-board setup using pinned Kria-PYNQ source.

Check the package on any Python 3.10+ installation without PYNQ:

```sh
python3 run_on_board.py --verify-only
```

On an error or timeout, preserve the log, reload the overlay or reboot before
retrying. Do not continue using a partially loaded/armed model. The first smoke
test does not cover malformed packets, reset recovery or all dataset examples.

## Rebuild from the research checkout

With the project's Python environment containing NumPy:

```sh
.venv/bin/python board/kv260/sdcard/prepare_payload.py --output /path/to/new/EAT_FPGA
```

The script retrieves the exact archived bitstream from Git, verifies its recorded
hash, regenerates the ABI2 typed model packets, independently replays each frozen
input with the integer reference, and checks serialization and payload hashes.
It refuses to overwrite an existing output directory. Raw OS images and generated
payloads belong in ignored local storage, not in the source repository.

## Official references

- [Canonical images for AMD boards](https://ubuntu.com/download/amd)
- [AMD SD-card boot instructions](https://xilinx.github.io/kria-apps-docs/kv260/2022.1/linux_boot/ubuntu_24_04/build/html/docs/sdcard.html)
- [Kria-PYNQ installation](https://github.com/Xilinx/Kria-PYNQ)
- [AMD boot-firmware guidance](https://xilinx.github.io/kria-apps-docs/kv260/2022.1/linux_boot/ubuntu_24_04/build/html/docs/fwupdate.html)
