#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Build time: U-Boot script text -> aml_autoscript / cfgload (legacy image, type script)
and cfgload_env (the same commands as one environment variable, run by "ceboot").

Usage: mkscript.py script.txt outdir [name]
"""
import os
import re
import struct
import sys
import zlib


def legacyScript(text, name):
	body = text.encode()
	data = struct.pack(">II", len(body), 0) + body           # one part, then the end marker
	header = struct.pack(">7I4B32s", 0x27051956, 0, 0, len(data), 0, 0, zlib.crc32(data),
	                     5, 22, 6, 0, name.encode()[:31])       # Linux, ARM64, script, no compression
	crc = zlib.crc32(header)
	return header[:4] + struct.pack(">I", crc) + header[8:] + data


def oneLine(text):
	"""The script as one line of ';'-separated commands (comments and indentation dropped)."""
	out = ""
	for line in text.splitlines():
		line = re.sub(r"\s+", " ", line.split("#", 1)[0]).strip()
		if not line:
			continue
		out += line + (" " if re.search(r"(^|\s)(then|do|else)$", line) else "; ")
	return out.strip()


def main(source, outdir, name="amlx5m boot"):
	text = open(source).read()
	script = legacyScript(text, name)
	os.makedirs(outdir, exist_ok=True)
	for target in ("aml_autoscript", "cfgload"):
		with open(os.path.join(outdir, target), "wb") as f:
			f.write(script)
	env = oneLine(text).replace('"', '\\"')
	with open(os.path.join(outdir, "cfgload_env"), "w") as f:
		f.write(f"amlx5m_boot={env}\nceboot=run amlx5m_boot\n")
	print(f"{outdir}: aml_autoscript/cfgload {len(script)} bytes, cfgload_env {len(env)} chars")


if __name__ == "__main__":
	main(*sys.argv[1:])
