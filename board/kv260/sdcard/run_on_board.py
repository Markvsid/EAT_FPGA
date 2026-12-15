"""First-board ABI2/DMA smoke test. Exact success is reported only after real hardware reads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import time


def verify(root):
    hashes = json.loads((root / 'SHA256SUMS.json').read_text())
    for name, expected in hashes.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError('Invalid payload path: ' + name)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Payload checksum mismatch: ' + name)
    metadata = json.loads((root / 'deployment.json').read_text())
    for case in metadata['cases']:
        folder = root / 'models' / case
        info = json.loads((folder / 'case.json').read_text())
        if len((folder / 'input_int8.bin').read_bytes()) != info['input_bytes']:
            raise ValueError('Incorrect input size: ' + case)
        expected = struct.unpack('<' + 'i' * info['classes'], (folder / 'expected_logits.bin').read_bytes())
        if list(expected) != info['expected_logits']:
            raise ValueError('Expected logit encoding mismatch: ' + case)
    return metadata


def wait_for(predicate, timeout, description):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= deadline:
            raise TimeoutError(description)
        time.sleep(0.0005)


class Accelerator:
    def __init__(self, mmio, dma, allocate, np, timeout):
        self.mmio, self.dma, self.allocate, self.np, self.timeout = mmio, dma, allocate, np, timeout
        if (mmio.read(0x14), mmio.read(0x18)) != (0x00020000, 2):
            raise RuntimeError('FPGA ABI/numeric version mismatch')

    def clear(self):
        if self.mmio.read(8) & 1:
            raise RuntimeError('Accelerator is busy')
        self.mmio.write(0, 4)

    def done(self):
        status = self.mmio.read(8)
        if status & 4:
            raise RuntimeError('Accelerator error code ' + str(self.mmio.read(12)))
        return bool(status & 2) and not bool(status & 1)

    def dma_wait(self, receive=False):
        channel = self.dma.recvchannel if receive else self.dma.sendchannel
        offset = 0x34 if receive else 0x04
        def idle():
            status = self.dma.mmio.read(offset)
            if status & 0x770:
                raise RuntimeError(f'AXI DMA error status {status:#x}')
            return channel.idle
        wait_for(idle, self.timeout, 'AXI DMA transfer timed out')
        channel.wait()  # idle already established; performs receive cache invalidation

    def reset_dma(self):
        self.dma.mmio.write(0, 4)
        wait_for(lambda: not self.dma.mmio.read(0) & 4, 2, 'AXI DMA reset timed out')

    def load(self, data, kind, raw=False):
        self.clear()
        buf = self.allocate(shape=(len(data),), dtype=self.np.uint8)
        try:
            buf[:] = self.np.frombuffer(data, dtype=self.np.uint8)
            self.mmio.write(0x74, 0 if raw else 1)
            self.mmio.write(0x68, kind)
            self.mmio.write(0x60, 0)
            self.mmio.write(0x64, len(data))
            self.mmio.write(0, 2)
            self.dma.sendchannel.transfer(buf)
            self.dma_wait()
            wait_for(self.done, self.timeout, 'Accelerator load completion timed out')
        except BaseException:
            self.reset_dma()
            raise
        finally:
            buf.freebuffer()

    def run_case(self, folder, inference_id):
        info = json.loads((folder / 'case.json').read_text())
        self.clear()
        self.mmio.write(4, info['mode'])
        self.mmio.write(0x10, (info['bank'] << 4) | info['workload'])
        for i, word in enumerate(info['identity_words_le']):
            self.mmio.write(0x20 + 4*i, word)
        for transfer in info['transfers']:
            self.load((folder / transfer['file']).read_bytes(), transfer['kind_id'])
        self.clear()
        self.mmio.write(0, 16)
        wait_for(self.done, self.timeout, 'Bank arm timed out')
        if not self.mmio.read(8) & 8:
            raise RuntimeError('Model bank did not arm')
        loaded = [self.mmio.read(0x40 + i*4) for i in range(8)]
        if loaded != info['identity_words_le']:
            raise RuntimeError('Loaded model identity mismatch')
        self.load((folder / 'input_int8.bin').read_bytes(), 0, raw=True)
        results = []
        for repeat in range(2):
            output = self.allocate(shape=(info['classes'],), dtype=self.np.int32)
            try:
                self.clear()
                self.mmio.write(0x1c, inference_id + repeat)
                self.dma.recvchannel.transfer(output)
                started = time.monotonic()
                self.mmio.write(0, 1)
                self.dma_wait(receive=True)
                wait_for(self.done, self.timeout, 'Inference completion timed out')
                elapsed = time.monotonic() - started
                logits = [int(v) for v in output]
                if logits != info['expected_logits']:
                    raise RuntimeError(f"Exact logit mismatch for {info['case']}: {logits}")
                snapshot = self.mmio.read(0x70)
                counters = [self.mmio.read(0x100+i*8) | (self.mmio.read(0x104+i*8) << 32) for i in range(11)]
                if snapshot != inference_id + repeat:
                    raise RuntimeError('Counter snapshot identity mismatch')
                result = {'case': info['case'], 'repeat': repeat, 'status': 'exact_board_logits_passed',
                          'logits': logits, 'snapshot_id': snapshot, 'counters': counters,
                          'host_observed_seconds': elapsed,
                          'timing_boundary': 'Python start through output and completion polling; bring-up only, not a controlled benchmark'}
                results.append(result)
                print(json.dumps(result), flush=True)
            except BaseException:
                self.reset_dma()
                raise
            finally:
                output.freebuffer()
        return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--case', default='har_quality_seed17')
    parser.add_argument('--all', action='store_true')
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--report', type=Path, default=Path('/var/tmp/eat-fpga-board-results.json'))
    args = parser.parse_args()
    root = args.payload.resolve()
    metadata = verify(root)
    if args.verify_only:
        print('Payload checksums and fixtures passed:', len(metadata['cases']), 'cases; no board test performed')
        return
    selected = metadata['cases'] if args.all else [args.case]
    if any(case not in metadata['cases'] for case in selected):
        parser.error('Unknown frozen test case')
    if os.geteuid() != 0 or os.uname().machine not in ['aarch64', 'arm64']:
        raise RuntimeError('Run as root on the KV260 after installing Kria-PYNQ')
    from pynq import MMIO, Overlay, allocate
    import numpy as np
    overlay = Overlay(str(root / 'overlay/eat_kv260.bit'), download=True)
    for name, address in [('eat_accel_0', 0xA0000000), ('axi_dma_0', 0xA0010000)]:
        if overlay.ip_dict[name]['phys_addr'] != address:
            raise RuntimeError('Hardware handoff address mismatch: ' + name)
    accelerator = Accelerator(MMIO(0xA0000000, 0x10000), overlay.axi_dma_0, allocate, np, args.timeout)
    results = []
    for i, case in enumerate(selected):
        results.extend(accelerator.run_case(root / 'models' / case, 1000 + 10*i))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({'status': 'board_smoke_passed', 'deployment': metadata, 'results': results}, indent=2) + '\n')
    print('Board report:', args.report)


if __name__ == '__main__':
    main()
