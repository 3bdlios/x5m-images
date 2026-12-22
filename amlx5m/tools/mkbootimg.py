#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Build time: kernel + initramfs -> Android boot image v0 (what the vendor U-Boot starts).

The header id (bytes 576..608) is the SHA-1 of kernel, its size, ramdisk, its size and the
(empty) second stage with its size; the boot menu compares it, so it must be right.

Usage: mkbootimg.py kernel.gz initrd.gz out.img [kernel|recovery]
The header's name field carries the version from ../VERSION: "amlx5m 1.2.3".
  kernel:   load addresses 0x2000000 / 0x1000000 (amlx5m/kernel.img and partition 2)
  recovery: load addresses 0x10000000 / 0x18000000 (recovery.img of the vendor update mode)
"""
import hashlib
import os
import struct
import sys

PAGE = 2048
CMDLINE = b"fbcon=map:9 amlx3sd.sd=1 amlx5m=1"
ADDRESSES = {"kernel": (0x2000000, 0x1000000), "recovery": (0x10000000, 0x18000000)}


def pad(data):
	return data + b"\0" * (-len(data) % PAGE)


def build(kernel, ramdisk, kind="kernel", name=b""):
	kaddr, raddr = ADDRESSES[kind]
	sha = hashlib.sha1()
	for part in (kernel, ramdisk, b""):
		sha.update(part)
		sha.update(struct.pack("<I", len(part)))
	header = struct.pack("<8s10I16s512s32s1024s", b"ANDROID!", len(kernel), kaddr, len(ramdisk), raddr,
	                     0, 0xF00000, 0x10000, PAGE, 0, 0, name[:15], CMDLINE, sha.digest(), b"")
	return pad(header) + pad(kernel) + pad(ramdisk)


if __name__ == "__main__":
	kernelPath, ramdiskPath, out = sys.argv[1:4]
	kind = sys.argv[4] if len(sys.argv) > 4 else "kernel"
	version = open(os.path.join(os.path.dirname(__file__), "..", "VERSION")).read().strip()
	image = build(open(kernelPath, "rb").read(), open(ramdiskPath, "rb").read(), kind, f"amlx5m {version}".encode())
	open(out, "wb").write(image)
	print(f"{out}: {kind} image, {len(image)} bytes")
