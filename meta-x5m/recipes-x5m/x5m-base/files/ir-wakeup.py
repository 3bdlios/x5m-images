#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# X5M (amlx5m). Copyright 2026 FARES3NZI.
"""The power keys of the taught remote, for the standby processor (x5m_ir_wakeup).

	ir-wakeup.py keymap.toml	(print: only show them)

It wakes the box from deep standby with the raw NEC frames of these keys. The scancodes of
the keymap are those of the kernel's NEC decoder: nec AACC, necx AAaaCC, nec-32 aaAAccCC."""
import re
import subprocess
import sys

KEYS = ("KEY_POWER", "KEY_POWER2", "KEY_WAKEUP")
PARAMETER = "/sys/module/x5m_ir_wakeup/parameters/keys"


def frame(variant, scan):
	command = scan & 0xFF
	inverted = command ^ 0xFF
	if variant == "nec" and scan <= 0xFFFF:
		address = scan >> 8
		second = address ^ 0xFF
	elif variant == "necx" and scan <= 0xFFFFFF:
		address, second = scan >> 16, scan >> 8 & 0xFF
	elif variant == "nec-32":
		address, second, inverted = scan >> 16 & 0xFF, scan >> 24, scan >> 8 & 0xFF
	else:
		return None
	return inverted << 24 | command << 16 | second << 8 | address


def frames(text):
	found, variant = [], ""
	for line in text.splitlines():
		m = re.match(r'\s*(protocol|variant)\s*=\s*"([^"]*)"', line)
		if m:
			variant = m[2].lower()
			continue
		m = re.match(r'\s*(0x[0-9a-fA-F]+)\s*=\s*"(\w+)"', line)
		if m and m[2] in KEYS:
			value = frame(variant, int(m[1], 16))
			if value and value not in found:
				found.append(value)
	return found[:8]


def main():
	try:
		with open(sys.argv[1]) as f:
			keys = ",".join("0x%08x" % x for x in frames(f.read()))
	except OSError:
		keys = ""
	if sys.argv[2:] == ["print"]:
		print(keys)
		return
	# Without a taught remote the module still sends the keys of the box's original remote.
	subprocess.run(["/sbin/modprobe", "x5m_ir_wakeup"] + (["keys=" + keys] if keys else []), check=True)
	with open(PARAMETER) as f:
		if f.read().strip() == keys:
			return
	with open(PARAMETER, "w") as f:
		f.write(keys + "\n")


if __name__ == "__main__":
	main()
