"""Run the six seed-17 HAR and Speech smoke cases on the already-programmed 100 MHz EAT KV260 design."""

import argparse
import ctypes
import hashlib
import json
import mmap
import os
from pathlib import Path
import struct
import time


def read_words(path):
    return [int(line, 16) for line in path.read_text().splitlines()]


def pack_words(words):
    return struct.pack(f"<{len(words)}Q", *words)


def fixture(directory):
    schema = json.loads((Path(__file__).resolve().parent / "image_schema.json").read_text())
    memory = read_words(directory / "memory.hex")
    regions = schema["regions"]
    profile_start = regions[-1]["offset"]
    profile = memory[profile_start:profile_start + schema["profile_words"]]
    if len(memory) != schema["bank_words"] or profile[:3] != [schema["magic"], 0x20000, 2]:
        raise ValueError("Expected an ABI2 fixture")
    workload, mode = profile[3:5]
    if workload not in (0, 1) or mode not in (0, 1, 2):
        raise ValueError("Unsupported workload or policy mode")
    packets = [(9, pack_words(profile))]
    for kind, region in enumerate(regions[:-1]):
        count = profile[16 + kind]
        if count > region["words"]:
            raise ValueError(f"Region {kind} exceeds its fixture allocation")
        start = region["offset"]
        if count:
            packets.append((kind, pack_words(memory[start:start + count])))
    raw = pack_words(read_words(directory / "input.hex"))
    expected = [struct.unpack("<q", pack_words([word]))[0]
                for word in read_words(directory / "logits.hex")]
    if len(raw) != (1152, 2560)[workload] or len(expected) != (6, 35)[workload] or not any(profile[32:40]):
        raise ValueError("Malformed test input, output, or model identity")
    return packets, profile[32:40], raw, expected, workload, mode


def wait_for(label, predicate):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.001)
    raise TimeoutError(label)


def run(packets, identity, raw, expected, workload, mode, bank, examples, output):
    with open("/dev/mem", "r+b", buffering=0, opener=open_sync) as device:
        with RegisterPage(device, 0xA0000000) as registers, RegisterPage(device, 0xA0010000) as dma:
            return run_dma(registers, dma, packets, identity, raw, expected, workload, mode, bank, examples, output)


def open_sync(path, flags):
    return os.open(path, flags | os.O_SYNC)


class RegisterPage:
    def __init__(self, device, address):
        self.page = mmap.mmap(device.fileno(), 4096, offset=address)
        self.base = ctypes.addressof(ctypes.c_char.from_buffer(self.page))
        self.mmio = ctypes.CDLL(str(Path(__file__).with_name("eat_mmio.so")))
        self.mmio.eat_read.argtypes = [ctypes.c_void_p]
        self.mmio.eat_read.restype = ctypes.c_uint32
        self.mmio.eat_write.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.mmio.eat_write.restype = None

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self.page.close()

    def read(self, offset):
        return self.mmio.eat_read(self.base + offset)

    def write(self, offset, value):
        self.mmio.eat_write(self.base + offset, value)


def run_dma(registers, dma, packets, identity, raw, expected, workload, mode, bank, examples, output):
    import fcntl

    if (registers.read(0x14), registers.read(0x18)) != (0x20000, 2):
        raise RuntimeError("The loaded design did not report EAT ABI 2")
    if registers.read(0x08) & 1:
        raise RuntimeError("The accelerator is already busy")

    def reset_dma():
        dma.write(0, 4)
        wait_for("DMA reset did not complete", lambda: not dma.read(0) & 4)

    def launch(channel, address, length):
        end = address + length
        in_ddr = (0 <= address < end <= 0x80000000
                  or 0x800000000 <= address < end <= 0x1000000000)
        if address % 16 or not in_ddr:
            raise RuntimeError(f"DMA buffer address is outside aligned PS DDR: {address:#x}")
        dma.write(channel + 4, 0x7000)
        dma.write(channel, 1)
        wait_for("DMA channel stayed halted", lambda: not dma.read(channel + 4) & 1)
        dma.write(channel + 0x18, address & 0xFFFFFFFF)
        dma.write(channel + 0x1C, address >> 32)
        dma.write(channel + 0x28, length)

    def dma_done(channel):
        status = dma.read(channel + 4)
        if status & 0x4770:
            raise RuntimeError(f"DMA channel {channel:#x} error, status {status:#x}")
        return status & 0x1000 and status & 2

    def accelerator_done():
        status = registers.read(8)
        if status & 4:
            raise RuntimeError(f"EAT error {registers.read(12)}, status {status:#x}")
        return status & 2 and not status & 1

    reset_dma()
    tx_size = 0xC0000
    rx_size = len(expected) * 4
    if max(len(raw), *(len(data) for _, data in packets)) > tx_size:
        raise RuntimeError("Input exceeds the DMA buffer allocation")
    buffer = open("/dev/eat_dma_buffer", "r+b", buffering=0)
    address, = struct.unpack("<Q", buffer.read(8))
    shared = mmap.mmap(buffer.fileno(), 1024 * 1024)
    try:
        registers.write(0, 4)
        registers.write(4, mode)
        registers.write(0x10, (bank << 4) | workload)
        for index, word in enumerate(identity):
            registers.write(0x20 + 4 * index, word)
        inference_id = 4256
        registers.write(0x1C, inference_id)

        def send(kind, data, constants):
            shared[:len(data)] = data
            fcntl.ioctl(buffer, 0x4501)
            registers.write(0, 4)
            registers.write(0x74, int(constants))
            registers.write(0x68, kind)
            registers.write(0x60, 0)
            registers.write(0x64, len(data))
            registers.write(0, 2)
            launch(0, address, len(data))
            wait_for(f"MM2S timed out for transfer kind {kind}", lambda: dma_done(0))
            wait_for(f"EAT transfer kind {kind} timed out", accelerator_done)

        model_start = time.monotonic()
        for kind, data in packets:
            send(kind, data, True)
        registers.write(0, 4)
        registers.write(0, 16)
        wait_for("Model arm timed out", accelerator_done)
        loaded_identity = [registers.read(0x40 + 4 * index) for index in range(8)]
        if not registers.read(8) & 8 or loaded_identity != identity:
            raise RuntimeError("The accelerator did not arm the expected model")
        model_seconds = time.monotonic() - model_start
        print("Model loaded and armed", flush=True)

        count = errors = correct = 0
        for index, (frame, reference, label) in enumerate(examples):
            inference_id = 4256 + index
            registers.write(0x1C, inference_id)
            inference_start = time.monotonic()
            send(0, frame, False)
            shared[tx_size:tx_size + rx_size] = bytes(rx_size)
            fcntl.ioctl(buffer, 0x4501)
            launch(0x30, address + tx_size, rx_size)
            registers.write(0, 4)
            registers.write(0, 1)
            wait_for("S2MM timed out waiting for logits", lambda: dma_done(0x30))
            wait_for("EAT inference did not complete", accelerator_done)
            if dma.read(0x58) != rx_size or registers.read(0x70) != inference_id:
                raise RuntimeError("DMA output length or inference snapshot ID mismatch")
            fcntl.ioctl(buffer, 0x4501)
            actual = list(struct.unpack_from(f"<{len(expected)}i", shared, tx_size))
            host_inference_seconds = time.monotonic() - inference_start
            cycles = registers.read(0x100) | (registers.read(0x104) << 32)
            counters = [registers.read(0x100 + 8 * i) | (registers.read(0x104 + 8 * i) << 32)
                        for i in range(11)]
            reference_errors = sum(a != b for a, b in zip(actual, reference))
            prediction = max(range(len(actual)), key=actual.__getitem__)
            output.write(json.dumps({
                "index": index, "logits": actual, "prediction": prediction, "label": label,
                "mismatching_logits": reference_errors, "kernel_cycles": cycles,
                "counters": counters, "host_input_to_logits_seconds": host_inference_seconds,
            }, separators=(",", ":")) + "\n")
            count += 1
            errors += reference_errors
            correct += prediction == label
            if count % 250 == 0:
                output.flush()
                print(f"Progress: {count} frames, {errors} mismatching logits", flush=True)

        return {"frames": count, "mismatching_logits": errors, "correct": correct,
                "model_load_seconds": model_seconds}
    finally:
        reset_dma()
        shared.close()
        buffer.close()



def main():
    parser = argparse.ArgumentParser(description="Verify the official HAR test partition on the KV260")
    parser.add_argument("--case", action="append", choices=[
        "har_quality_seed17", "har_balanced_seed17", "har_energy_saver_seed17"])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    holdout = folder / "holdout"
    metadata = json.loads((holdout / "holdout.json").read_text())
    case_config = json.loads((folder / "cases.json").read_text())
    labels = list(struct.iter_unpack("<i", (holdout / "labels.bin").read_bytes()))
    count = metadata["frames"]
    size = metadata["frame_bytes"]
    if len(labels) != count or not 0 < (args.limit or count) <= count:
        raise ValueError("Invalid dataset size or limit")
    args.output.mkdir(parents=True, exist_ok=False)
    summaries = []
    for name in args.case or metadata["cases"]:
        data = fixture(folder / name)
        case = metadata["cases"][name]
        frames = (holdout / case["input"]).read_bytes()
        reference = (holdout / case["expected"]).read_bytes()
        if (len(frames) != count * size or len(reference) != count * 24 or
                hashlib.sha256(frames).hexdigest() != case["input_sha256"] or
                hashlib.sha256(reference).hexdigest() != case["expected_sha256"]):
            raise ValueError(f"{name}: dataset payload verification failed")
        if data[2] != frames[:size] or data[3] != list(struct.unpack_from("<6i", reference)):
            raise ValueError(f"{name}: fixture differs from dataset frame zero")
        examples = ((frames[i * size:(i + 1) * size],
                     list(struct.unpack_from("<6i", reference, i * 24)), labels[i][0])
                    for i in range(args.limit or count))
        print(f"Starting {name}", flush=True)
        with (args.output / (name + ".jsonl")).open("w") as output:
            summary = run(*data, bank=case_config[name]["bank"], examples=examples, output=output)
        summary["case"] = name
        summaries.append(summary)
        print("EAT_HOLDOUT " + json.dumps(summary), flush=True)
        (args.output / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")
    if any(s["mismatching_logits"] for s in summaries):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
