#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# X5M packages. Copyright 2026 FARES3NZI.
"""Builds an opkg package (.ipk) from a folder: CONTROL/ (control, postinst, prerm, ...)
and the files of the package beside it. Owner root, times fixed: the same input gives the
same package.

Usage: mkipk.py <package folder> <output folder>
"""
import io
import os
import sys
import tarfile

MTIME = 1798502400  # 2026-12-23


def tarball(root, names=None, prefix="./"):
	data = io.BytesIO()
	with tarfile.open(fileobj=data, mode="w:gz", format=tarfile.GNU_FORMAT, compresslevel=9) as tar:
		def add(path, arc):
			info = tar.gettarinfo(path, arc)
			info.uid = info.gid = 0
			info.uname = info.gname = "root"
			info.mtime = MTIME
			if info.isfile():
				with open(path, "rb") as f:
					tar.addfile(info, f)
			else:
				tar.addfile(info)
		for folder, dirs, files in os.walk(root):
			dirs.sort()
			rel = os.path.relpath(folder, root)
			if rel == "." and names is None:
				dirs[:] = [d for d in dirs if d != "CONTROL"]
			for name in sorted(dirs) + sorted(files):
				if names is not None and name not in names:
					continue
				path = os.path.join(folder, name)
				add(path, prefix + os.path.normpath(os.path.join(rel, name)).lstrip("./"))
			if names is not None:
				break
	return data.getvalue()


def ar(members):
	out = io.BytesIO()
	out.write(b"!<arch>\n")
	for name, data in members:
		out.write(f"{name + '/':<16}{MTIME:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode())
		out.write(data)
		if len(data) % 2:
			out.write(b"\n")
	return out.getvalue()


def control(folder):
	fields = {}
	for line in open(os.path.join(folder, "CONTROL", "control")):
		if ":" in line and not line.startswith(" "):
			key, value = line.split(":", 1)
			fields[key.strip()] = value.strip()
	return fields


def main(folder, out):
	fields = control(folder)
	ctl = os.path.join(folder, "CONTROL")
	for name in os.listdir(ctl):
		if name in ("preinst", "postinst", "prerm", "postrm"):
			os.chmod(os.path.join(ctl, name), 0o755)
	package = ar([
		("debian-binary", b"2.0\n"),
		("control.tar.gz", tarball(ctl, names=set(os.listdir(ctl)))),
		("data.tar.gz", tarball(folder)),
	])
	name = f"{fields['Package']}_{fields['Version']}_{fields['Architecture']}.ipk"
	os.makedirs(out, exist_ok=True)
	with open(os.path.join(out, name), "wb") as f:
		f.write(package)
	print(name, len(package))


if __name__ == "__main__":
	main(*sys.argv[1:3])
