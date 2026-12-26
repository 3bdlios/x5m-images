#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# X5M. Copyright 2026 FARES3NZI.
"""The front display of this box, from its own Android: /vendor/etc/fpanel/cfg_fp.ini names
the controller and its GPIO numbers. Prints the parameters of x5m_display.ko
("chip=aip1944 clk=GPIODV_3 dio=GPIODV_4 stb=GPIOD_4"), nothing for a box without a display.

The answer is kept in /etc/x5m/frontpanel.conf: Android is read (only read) once.
"""
import os
import re
import subprocess
import sys

CONF = "/etc/x5m/frontpanel.conf"
VENDOR_FILE = "etc/fpanel/cfg_fp.ini"
GPIO_BASE = 428		# first GPIO number of the S7D periphs bank, in Android as here
BANKS = ((0, "GPIOE_"), (2, "GPIOB_"), (16, "GPIOC_"), (24, "GPIOD_"), (29, "GPIODV_"),
         (36, "GPIOH_"), (48, "GPIOX_"), (68, "GPIOZ_"), (81, None))
CHIPS = {0: "fd650", 5: "aip1944"}	# cfg_fp.ini types this driver knows


def pinName(number):
	index = number - GPIO_BASE
	for (first, name), (nextFirst, _) in zip(BANKS, BANKS[1:]):
		if first <= index < nextFirst and name:
			return f"{name}{index - first}"
	return None


def parse(text):
	"""[{type, clk, din, stb, ...}] of cfg_fp.ini."""
	configs, current = {}, None
	for line in text.splitlines():
		line = line.split(";")[0].strip()
		m = re.fullmatch(r"\[cfg(\d+)_info\]", line)
		if m:
			current = configs.setdefault(int(m[1]), {})
			continue
		m = re.fullmatch(r"(\w+)\s*=\s*(\d+)", line)
		if m and current is not None:
			current[m[1]] = int(m[2])
	return [configs[k] for k in sorted(configs)]


def choose(configs):
	"""The parameters of the first configuration x5m_display drives; a three wire
	controller first (Android lists the FD650 of other boards before it)."""
	for cfg in sorted(configs, key=lambda c: c.get("type") != 5):
		chip = CHIPS.get(cfg.get("type"))
		if not chip:
			continue
		lines = {"clk": pinName(cfg.get("clk", -1)), "dio": pinName(cfg.get("din", -1))}
		if chip != "fd650":
			lines["stb"] = pinName(cfg.get("stb", -1))
		if all(lines.values()):
			return f"chip={chip} " + " ".join(f"{k}={v}" for k, v in lines.items())
	return ""


def fromAndroid():
	sys.path.insert(0, "/usr/lib/amlx5m")
	from amlx5m import android
	source = android.vendorSource(log=lambda *a: None)
	if not source:
		return None
	mnt = "/run/x5m-vendor"
	os.makedirs(mnt, exist_ok=True)
	with android.ReadOnlyLoop(*source, tmp="/run/x5m-vendor.img") as loop:
		for fs in ("erofs", "ext4"):
			if subprocess.run(["mount", "-t", fs, "-o", "ro", loop, mnt], capture_output=True).returncode == 0:
				break
		else:
			return None
		try:
			path = os.path.join(mnt, VENDOR_FILE)
			return open(path, errors="replace").read() if os.path.exists(path) else ""
		finally:
			subprocess.run(["umount", mnt])
			os.rmdir(mnt)


def main():
	if os.path.exists(CONF):
		print(open(CONF).read().strip())
		return
	try:
		text = fromAndroid()
	except Exception as error:
		print(f"frontpanel: Android not read: {error}", file=sys.stderr)
		return	# no answer kept: tried again at the next start
	if text is None:
		return
	args = choose(parse(text))
	os.makedirs(os.path.dirname(CONF), exist_ok=True)
	with open(CONF, "w") as f:
		f.write(args + "\n")
	print(args)


if __name__ == "__main__":
	main()
