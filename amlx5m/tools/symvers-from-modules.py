#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Module.symvers for building modules that load on a released kernel, from its modules.

Every module of the release lists the symbols it uses with their CRC (__versions); the
modules that export symbols name them in __ksymtab_strings. Together this gives the CRC and
the owner (vmlinux or a module) of each symbol the release's modules use.

Usage: symvers-from-modules.py <lib/modules/VERSION> <Module.symvers out>
"""
import os
import struct
import sys


def sections(data):
	"""{name: bytes} of an ELF64 little endian file."""
	shoff, = struct.unpack_from("<Q", data, 0x28)
	shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 0x3A)
	heads = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shentsize) for i in range(shnum)]
	names = heads[shstrndx]
	out = {}
	for h in heads:
		nameAt = names[4] + h[0]
		name = data[nameAt:data.index(b"\0", nameAt)].decode()
		out[name] = data[h[4]:h[4] + h[5]] if h[1] != 8 else b""  # 8: SHT_NOBITS
	return out


def modinfo(sec):
	return dict(x.split("=", 1) for x in sec.get(".modinfo", b"").decode(errors="replace").split("\0") if "=" in x)


def main(root, out):
	crcs, owners = {}, {}
	for folder, _, files in os.walk(root):
		for f in files:
			if not f.endswith(".ko"):
				continue
			sec = sections(open(os.path.join(folder, f), "rb").read())
			name = modinfo(sec).get("name") or f[:-3].replace("-", "_")
			for at in range(0, len(sec.get("__versions", b"")), 64):
				crc, raw = struct.unpack_from("<Q56s", sec["__versions"], at)
				symbol = raw.split(b"\0")[0].decode()
				if crcs.setdefault(symbol, crc) != crc:
					sys.exit(f"{symbol}: two CRCs ({crcs[symbol]:#x}, {crc:#x})")
			for symbol in sec.get("__ksymtab_strings", b"").decode().split("\0"):
				if symbol:
					owners[symbol] = f"{os.path.relpath(folder, root)}/{name}".lstrip("./")
	with open(out, "w") as f:
		for symbol in sorted(crcs):
			f.write(f"{crcs[symbol]:#010x}\t{symbol}\t{owners.get(symbol, 'vmlinux')}\tEXPORT_SYMBOL\t\n")
	print(f"{len(crcs)} symbols, {sum(1 for s in crcs if s in owners)} from modules")


if __name__ == "__main__":
	main(*sys.argv[1:3])
