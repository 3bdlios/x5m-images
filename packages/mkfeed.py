#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# X5M packages. Copyright 2026 FARES3NZI.
"""Writes the opkg index (Packages, Packages.gz) of the .ipk files in a feed folder."""
import gzip
import hashlib
import io
import os
import subprocess
import sys
import tarfile


def control(path):
	data = open(path, "rb").read()
	pos = 8
	while pos < len(data):
		name = data[pos:pos + 16].decode().strip().rstrip("/")
		size = int(data[pos + 48:pos + 58])
		if name == "control.tar.gz":
			with tarfile.open(fileobj=io.BytesIO(data[pos + 60:pos + 60 + size])) as tar:
				return tar.extractfile("./control").read().decode().strip(), data
		pos += 60 + size + (size & 1)
	raise ValueError(f"{path}: no control.tar.gz")


def main(folder):
	entries = []
	for name in sorted(os.listdir(folder)):
		if not name.endswith(".ipk"):
			continue
		text, data = control(os.path.join(folder, name))
		entries.append(f"{text}\nFilename: {name}\nSize: {len(data)}\n"
		               f"MD5Sum: {hashlib.md5(data).hexdigest()}\nSHA256sum: {hashlib.sha256(data).hexdigest()}\n")
	index = "\n".join(entries).encode()
	open(os.path.join(folder, "Packages"), "wb").write(index)
	with open(os.path.join(folder, "Packages.gz"), "wb") as f:
		f.write(gzip.compress(index, mtime=0))
	print(len(entries), "packages")


if __name__ == "__main__":
	main(sys.argv[1])
