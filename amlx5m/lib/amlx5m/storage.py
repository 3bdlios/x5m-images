# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Block devices: the amlx5m medium (USB stick or SD card), the box's eMMC, mounts.

The medium has partition 1 FAT "AMLX5BOOT" (any AMLX<digit>BOOT is accepted, so the
Enigma2 slots of openATV images find it), 2 the raw kernel, 3 ext4 data with the slots,
and optionally 4 ext4 "hdd" (media disk). The eMMC (Android) is only ever read.
"""
import fcntl
import glob
import os
import re
import struct
import subprocess
import time

BLOCK = "/sys/class/block"
BLKROSET = 0x125D
BOOT_LABEL = re.compile(r"AMLX\dBOOT$")


def read(path, default=""):
	try:
		with open(path, encoding="utf-8", errors="replace") as f:
			return f.read().strip()
	except OSError:
		return default


def write(path, text, durable=True):
	"""Writes a small file safely (temp file, rename). durable: fsync before the rename. On
	FAT every fsync rewrites the allocation tables (0.7 s on a USB stick): files written
	together just before an unmount skip it, the unmount writes them all at once."""
	tmp = path + ".new"
	with open(tmp, "w", encoding="utf-8") as f:
		f.write(text)
		if durable:
			f.flush()
			os.fsync(f.fileno())
	os.replace(tmp, path)


def blkid(node, tag):
	try:
		out = subprocess.run(["blkid", "-p", "-s", tag, "-o", "value", node], capture_output=True, text=True, timeout=10)
		return out.stdout.strip()
	except (OSError, subprocess.TimeoutExpired):
		return ""


def sectors(name):
	return int(read(os.path.join(BLOCK, name, "size"), "0") or 0)


def diskOf(name):
	"""The whole disk a partition belongs to (sda1 -> sda)."""
	return os.path.basename(os.path.dirname(os.path.realpath(os.path.join(BLOCK, name))))


def partitionOf(disk, number):
	for path in glob.glob(os.path.join(BLOCK, disk, disk + "*")):
		if read(os.path.join(path, "partition")) == str(number):
			return os.path.basename(path)
	return None


def emmcDisk():
	"""The internal eMMC (mmcblkN of type MMC), None if there is none or more than one."""
	disks = [os.path.basename(p) for p in glob.glob(os.path.join(BLOCK, "mmcblk*"))
	         if re.fullmatch(r"mmcblk\d+", os.path.basename(p)) and read(os.path.join(p, "device", "type")) == "MMC"]
	return disks[0] if len(disks) == 1 else None


def emmcNames():
	"""Every block device of the eMMC: the disk, its (named) partitions, boot0 and boot1."""
	disk = emmcDisk()
	if not disk:
		return []
	base = os.path.realpath(os.path.join(BLOCK, disk))
	names = []
	for path in glob.glob(os.path.join(BLOCK, "*")):
		name, real = os.path.basename(path), os.path.realpath(path)
		if real == base or real.startswith(base + "/") or name.startswith(disk + "boot"):
			names.append(name)
	return sorted(names)


def protectEmmc(log=print):
	"""Makes every eMMC device read-only in the kernel (BLKROSET): nothing can write Android."""
	done = []
	for name in emmcNames():
		node = "/dev/" + name
		if not os.path.exists(node):
			continue
		try:
			fd = os.open(node, os.O_RDONLY)
			try:
				fcntl.ioctl(fd, BLKROSET, struct.pack("i", 1))
				done.append(name)
			finally:
				os.close(fd)
		except OSError as error:
			log(f"read-only {name}: {error}")
	log("eMMC read-only: " + (" ".join(done) or "no eMMC"))
	return done


class Medium:
	"""The amlx5m USB stick or SD card this box started from."""

	def __init__(self, wait=30, log=print):
		self.disk = self.boot = self.kernel = self.data = self.hdd = None
		emmc = emmcDisk()
		end = time.monotonic() + wait
		while not self.boot and time.monotonic() < end:
			for path in sorted(glob.glob(os.path.join(BLOCK, "*"))):
				name = os.path.basename(path)
				if read(os.path.join(path, "partition")) != "1" or diskOf(name) == emmc:
					continue
				node = "/dev/" + name
				if BOOT_LABEL.match(blkid(node, "LABEL")) and blkid(node, "TYPE") == "vfat":
					self.disk, self.boot = diskOf(name), name
					break
			if not self.boot:
				time.sleep(0.5)
		if not self.boot:
			raise OSError("no medium with a boot partition AMLXnBOOT")
		# Partitions of a USB stick appear one after the other.
		for _ in range(50):
			self.kernel, self.data = partitionOf(self.disk, 2), partitionOf(self.disk, 3)
			if self.kernel and self.data:
				break
			time.sleep(0.1)
		self.hdd = partitionOf(self.disk, 4)
		self.waited = round(wait - (end - time.monotonic()), 1)
		log(f"medium: {self.disk} boot={self.boot} kernel={self.kernel} data={self.data} part4={self.hdd} (found after {self.waited} s)")

	@staticmethod
	def node(name):
		return "/dev/" + name if name else None


def isMounted(path):
	path = os.path.realpath(path)
	for line in read("/proc/mounts").splitlines():
		fields = line.split()
		if len(fields) > 1 and fields[1] == path:
			return True
	return False


def mount(node, path, kind=None, options=None):
	os.makedirs(path, exist_ok=True)
	if isMounted(path):
		subprocess.run(["umount", path], capture_output=True)
	cmd = ["mount"] + (["-t", kind] if kind else []) + (["-o", options] if options else []) + [node, path]
	result = subprocess.run(cmd, capture_output=True, text=True)
	if result.returncode:
		raise OSError(f"mount {node} on {path}: {result.stderr.strip()}")


def umount(path):
	if isMounted(path):
		if subprocess.run(["umount", path], capture_output=True).returncode:
			subprocess.run(["umount", "-l", path], capture_output=True)


class Mounted:
	"""with Mounted(node, path, kind, options): ... (unmounted afterwards)."""

	def __init__(self, node, path, kind=None, options=None):
		self.args = (node, path, kind, options)

	def __enter__(self):
		mount(*self.args)
		return self.args[1]

	def __exit__(self, *_):
		umount(self.args[1])
