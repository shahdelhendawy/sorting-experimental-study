#!/usr/bin/env python3
"""Prepare reproducible real-world dictionary key datasets from /usr/share/dict/american-english."""

import json
import os
import random
import struct

DICT_PATH = "/usr/share/dict/american-english"
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datasets")


def pack_word_u64(word: str) -> int:
    b = word.encode("utf-8", errors="ignore")[:8].ljust(8, b"\x00")
    return struct.unpack(">Q", b)[0]


def pack_word_u32(word: str) -> int:
    b = word.encode("utf-8", errors="ignore")[:4].ljust(4, b"\x00")
    return struct.unpack(">I", b)[0]


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(DICT_PATH, "r", encoding="utf-8", errors="ignore") as f:
        words = [line.strip() for line in f if line.strip()]

    rng = random.Random(42)
    rng.shuffle(words)

    u64_keys = [pack_word_u64(w) for w in words]
    u32_keys = [pack_word_u32(w) for w in words]

    u64_path = os.path.join(OUT_DIR, "dict_u64.bin")
    u32_path = os.path.join(OUT_DIR, "dict_u32.bin")

    with open(u64_path, "wb") as f:
        f.write(struct.pack(f"<{len(u64_keys)}Q", *u64_keys))
    with open(u32_path, "wb") as f:
        f.write(struct.pack(f"<{len(u32_keys)}I", *u32_keys))

    meta = {
        "source": DICT_PATH,
        "count": len(words),
        "shuffle_seed": 42,
        "u64_encoding": "big-endian first 8 UTF-8 bytes zero-padded (stored little-endian uint64_t)",
        "u32_encoding": "big-endian first 4 UTF-8 bytes zero-padded (stored little-endian uint32_t)",
        "unique_u64": len(set(u64_keys)),
        "unique_u32": len(set(u32_keys)),
    }
    with open(os.path.join(OUT_DIR, "dataset_info.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"Wrote {len(words)} keys to {u64_path} and {u32_path}")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
