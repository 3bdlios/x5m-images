# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Start records and slots on the boot partition.

Files in the root of the boot partition (the names Enigma2's MultiBoot and ofgwrite use):
  STARTUP_1 .. STARTUP_4  one line per slot: "root=UUID=<data> rootsubdir=linuxrootfsN
                          kernel=<partition 2> kernelpolicy=slot1 rootfstype=ext4 rw rootwait"
  STARTUP                 the next start: a copy of one of the others
  STARTUP_ANDROID         "bootcmd=amlx5m android" (Enigma2 writes it to STARTUP for Android)
  STARTUP_RECOVERY        "bootcmd=amlx5m recovery"
  cmdline.txt             the record of the slot that ran last
  bootconfig.txt          "timeout=<seconds>" of the boot menu (0: no menu)
"""
import os
import re

from . import storage

SLOTS = (1, 2, 3, 4)
DEFAULT_TIMEOUT = 20
TIMEOUTS = (0, 3, 5, 10, 20, 30)


class Settings:
	def __init__(self, bootRoot, beforeWrite=None):
		self.root = bootRoot
		# The boot partition is mounted read-only in a normal start (a clean FAT unmounts at
		# once); beforeWrite makes it writable just before the first write.
		self.beforeWrite = beforeWrite or (lambda: None)

	def path(self, name):
		return os.path.join(self.root, name)

	def _write(self, path, text, durable=True):
		self.beforeWrite()
		storage.write(path, text, durable)

	# -- boot menu timeout

	def timeout(self):
		for line in storage.read(self.path("bootconfig.txt")).splitlines():
			m = re.match(r"\s*timeout\s*=\s*(\d+)", line)
			if m:
				return int(m[1])
		return DEFAULT_TIMEOUT

	def setTimeout(self, seconds):
		lines = storage.read(self.path("bootconfig.txt")).splitlines()
		lines = [line for line in lines if not re.match(r"\s*timeout\s*=", line)]
		if not any(line.startswith("#") for line in lines):
			lines.insert(0, "# Boot menu of the amlx5m boot system. timeout=0 starts the default slot without menu.")
		lines.append(f"timeout={seconds}")
		self._write(self.path("bootconfig.txt"), "\n".join(lines) + "\n")

	# -- other settings in bootconfig.txt (key=value)

	def get(self, key, default=""):
		for line in storage.read(self.path("bootconfig.txt")).splitlines():
			m = re.match(rf"\s*{re.escape(key)}\s*=\s*(.*?)\s*$", line)
			if m:
				return m[1]
		return default

	def set(self, key, value):
		lines = [line for line in storage.read(self.path("bootconfig.txt")).splitlines()
		         if not re.match(rf"\s*{re.escape(key)}\s*=", line)]
		lines.append(f"{key}={value}")
		self._write(self.path("bootconfig.txt"), "\n".join(lines) + "\n")

	def language(self):
		"""The chosen language, "" if none was chosen yet (first start)."""
		return self.get("language", "")

	# -- start records

	def record(self, name):
		return " ".join(storage.read(self.path(name)).split())

	def slotOf(self, record):
		"""Slot number of a start record, "android", "recovery" or None."""
		if "bootcmd=" in record:
			if "android" in record:
				return "android"
			if "recovery" in record:
				return "recovery"
		m = re.search(r"rootsubdir=linuxrootfs(\d)", record)
		return int(m[1]) if m and int(m[1]) in SLOTS else None

	def next(self):
		"""What STARTUP asks for: a slot number, "android", "recovery" (default: slot 1)."""
		return self.slotOf(self.record("STARTUP")) or 1

	def setNext(self, slot):
		name = {"android": "STARTUP_ANDROID", "recovery": "STARTUP_RECOVERY"}.get(slot, f"STARTUP_{slot}")
		self._write(self.path("STARTUP"), self.record(name) + "\n")

	def fixKernelDevice(self, kernelNode, dataUuid):
		"""Every slot record names this medium's kernel partition and data UUID (the medium
		may have been written from an image of another device name)."""
		for slot in SLOTS:
			name = f"STARTUP_{slot}"
			record = self.record(name)
			if not record:
				record = f"root=UUID={dataUuid} rootsubdir=linuxrootfs{slot} kernel={kernelNode} kernelpolicy=slot1 rootfstype=ext4 rw rootwait"
			new = re.sub(r"kernel=\S+", f"kernel={kernelNode}", record)
			if dataUuid:
				new = re.sub(r"root=UUID=\S+", f"root=UUID={dataUuid}", new)
			if new != record or not os.path.exists(self.path(name)):
				self._write(self.path(name), new + "\n")
		for name, text in (("STARTUP_ANDROID", "bootcmd=amlx5m android"), ("STARTUP_RECOVERY", "bootcmd=amlx5m recovery")):
			if self.record(name) != text:	# also a record of an earlier boot system
				self._write(self.path(name), text + "\n")
		current = self.record("STARTUP")
		if self.slotOf(current) in SLOTS:
			fixed = self.record(f"STARTUP_{self.slotOf(current)}")
			if fixed != current:
				self._write(self.path("STARTUP"), fixed + "\n")
		elif not current:
			self._write(self.path("STARTUP"), self.record("STARTUP_1") + "\n")

	def ranLast(self, slot):
		"""The slot that starts now becomes the next default. Written only when it changes:
		every FAT write costs seconds at the unmount on a USB stick."""
		record = self.record(f"STARTUP_{slot}")
		for name in ("cmdline.txt", "STARTUP"):
			if self.record(name) != record:
				self._write(self.path(name), record + "\n", durable=False)


def slotInfo(dataRoot, slot):
	"""{distro, version, date, text} of the image in a slot, None if the slot is empty."""
	root = os.path.join(dataRoot, f"linuxrootfs{slot}")
	if not (os.path.exists(os.path.join(root, "sbin", "init")) or os.path.islink(os.path.join(root, "sbin", "init"))):
		return None
	info = {}
	for name in ("usr/lib/enigma.info", "etc/image-version"):
		for line in storage.read(os.path.join(root, name)).splitlines():
			if "=" in line:
				key, value = line.split("=", 1)
				info.setdefault(key.strip(), value.strip().strip("'\""))
	distro = info.get("displaydistro") or info.get("distro") or info.get("creator") or "Enigma2"
	version = info.get("imgversion") or info.get("version") or ""
	model = info.get("displaymodel") or ""
	date = info.get("compiledate") or info.get("date") or info.get("build") or ""
	if re.fullmatch(r"\d{8}", date):
		date = f"{date[:4]}-{date[4:6]}-{date[6:]}"
	if model and len(model) <= 8:
		version = f"{version}  {model}".strip()
	text = " ".join(x for x in (distro, version, f"({date})" if date else "") if x)
	return {"distro": distro, "version": version, "date": date, "text": text}
