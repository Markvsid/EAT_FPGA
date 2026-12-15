# SD card preparation record, 15 December 2026

Status: **OS flashed and files verified; the card has not yet booted on the KV260.**

## Preparation

- Pulled `main` to `a30cfbc` before preparing deployment.
- Identified the 31.3 GB Secure Digital card by its `NO NAME` volume and empty
  `Hello World` folder. Backed up that placeholder locally before writing.
- Flashed Canonical's Kria Ubuntu Desktop 22.04 image with balenaEtcher 2.1.4.
  Etcher completed its full read-back validation and reported one successful target.
- Remounted `system-boot` and copied the EAT-FPGA package, OS provenance and card
  preparation records. Verified all **93 payload files** against the prepared source.
- Preserved the vendor's Ubuntu account and first-login password-expiry settings.
  Added cloud-init commands to install the pinned Kria-PYNQ runtime on the first
  network-connected boot. Installation logs go to `/var/log/eat-fpga-setup.log`.
- No QSPI firmware was changed and no physical FPGA inference was performed.

## Artifact identities

| Item | Identity |
| --- | --- |
| Deployment preparation source | `14b35367dcdcce33ac53b237ede0de7598c94cc5` |
| Archived bitstream/HWH commit | `395aaba186a36a287ee2ada5cc7db814d452b288` |
| Underlying board-build source | `ed096532005e5520bd3c64df2db6fddcdb520e60` plus archived carrier lookup patch |
| Requested bitstream clock | 100 MHz |
| OS compressed-image SHA-256 | `9c29e13617bfa41906299871341102f82642f35617f059a43a8da8a0e4fda8dc` |
| Payload hash-manifest SHA-256 | `22e6aa28ad417c1f6ebe0323e254e8bdd3065f25d23aa7702a3925bdccb7c095` |
| Configured cloud-init user-data SHA-256 | `a727953c8bdf74a242c6d6f86c713aa7f7c3ccf00fb6f85b4b05e532279817be` |

OS image: `https://people.canonical.com/~platform/images/xilinx/kria-ubuntu-22.04/iot-limerick-kria-classic-desktop-2204-20240304-165.img.xz`. XZ decompression completed with CRC64 integrity
checking. The vendor download directory did not provide a separate SHA file;
the SHA above records the downloaded bytes rather than claiming a vendor signature.

The archived `.bit` and `.hwh` match their published SHA-256 values. Newer main
RTL has synthesis-only improvements and is not the RTL in this archived bitstream.
The package records that distinction in `deployment.json`.

## Checks completed

- Independently replayed all six seed-17 HAR/speech mode fixtures with the integer
  reference; every saved expected logit matched.
- Checked typed binary packet serialization, identity-word endianness, input
  sizes and expected INT32 output encoding.
- Rejected a deliberately corrupted input fixture with the integrity checker,
  restored the original bytes, and passed verification again.
- Checked Python/shell syntax and the smoke driver's timeout and wrong-ABI guards.
- Parsed the configured cloud-init YAML and checked that the stock account and
  password-expiry policy were retained.
- Existing manuscript source/evidence checks still pass.

The PYNQ host driver is new bring-up software. These host-side checks do not
establish real-board execution, DMA/cache behavior, reset recovery, latency,
power or full-dataset correctness.

## Next person / first boot

See [README.md](README.md). Insert the card, connect Ethernet with internet access,
and complete Ubuntu login. Allow the first-boot runtime installation to complete;
monitor it with `sudo tail -f /var/log/eat-fpga-setup.log`. Then run
`sudo eat-fpga-smoke` for two exact HAR Quality checks, followed by
`sudo eat-fpga-smoke --all` for all six fixtures. Preserve the resulting
`/var/tmp/eat-fpga-board-results.json` as hardware evidence. Check the SOM's QSPI
firmware compatibility if Ubuntu does not boot.

The local raw OS image, placeholder backup and detailed card-preparation JSON
are under ignored `.tools/kv260_sd_2026-12-15/`; large images are not committed.
