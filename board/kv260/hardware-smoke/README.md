# EAT KV260 hardware smoke test

Two hardware runs passed on the KV260 with Ubuntu 22.04.4 and kernel
5.15.0-1027-xilinx-zynqmp. Both produced six exact HAR Quality logits
[-12257, -10602, -16288, 2821, 27439, -10878] in 28,303,677 kernel cycles.
Linux reported pl0_ref at 99,999,999 Hz, and xmutil showed eat-kv260
in slot 0. The bitstream is the archived 100 MHz build from 395aaba.

See [the recorded results](RESULTS.md) for the run output and SHA-256
checksums. Extract `har-quality-seed17-fixture.zip` into this directory.
Download `eat_kv260.bit` from the
[archived build](https://github.com/Markvsid/EAT_FPGA/tree/395aaba186a36a287ee2ada5cc7db814d452b288/rtl/build/kv260_resume_20261210T030620Z).
Create `eat_kv260.bit.bin` using Vivado Bootgen 2025.2. Save
`all: { eat_kv260.bit }` as `eat_kv260.bif` in the same directory, then run:

```sh
bootgen -arch zynqmp -image eat_kv260.bif -process_bitstream bin -w on
```

Copy the bitstream binary and this directory to the KV260.

## Build on the board

Requires gcc, make, device-tree-compiler, and headers for the running
Ubuntu kernel. Run from the extracted bundle directory.

```sh
dtc -@ -I dts -O dtb -o eat_kv260.dtbo eat_kv260.dts
gcc -O2 -Wall -Werror -shared -fPIC -o eat_mmio.so eat_mmio.c
make -C /lib/modules/$(uname -r)/build M="$PWD" modules
python3 kv260_smoke_coherent.py --check-fixture
```

## Load and test

Install the Linux firmware package once:

```sh
sudo install -D -m 644 eat_kv260.bit.bin /lib/firmware/xilinx/eat-kv260/eat_kv260.bit.bin
sudo install -m 644 eat_kv260.dtbo /lib/firmware/xilinx/eat-kv260/eat_kv260.dtbo
sudo install -m 644 /lib/firmware/xilinx/k26-starter-kits/shell.json /lib/firmware/xilinx/eat-kv260/shell.json
```

Use sudo xmutil listapps to see which overlay is active. If the
k26-starter-kits overlay is active, unload it with sudo xmutil unloadapp
before loading EAT. If eat-kv260 is already active, proceed to the DMA helper.

```sh
sudo xmutil loadapp eat-kv260
sudo insmod ./eat_dma_buffer.ko
sudo python3 -u kv260_smoke_coherent.py
```

The test uses bank 0 and assumes exclusive access to EAT and its DMA.
Skip insmod for a repeat run if /dev/eat_dma_buffer already exists.
After rebooting, check the active overlay and reload the module.

## One-command demo after board preparation

After installing the firmware package and building the helper and MMIO library
above, run `sudo bash ~/eat-kv260-bringup/run-demo.sh` from the serial console.
This script loads EAT if the starter-kit overlay is active, loads the helper
module as needed, and runs the original HAR Quality test. We verified it after
restoring the starter-kit overlay and removing the helper module.
