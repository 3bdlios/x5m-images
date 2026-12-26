# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Block devices: the amlx5m medium (USB stick or SD card), the box's eMMC, mounts.

The medium has partition 1 FAT "AMLX5BOOT" (any AMLX<digit>BOOT is accepted, so the
Enigma2 slots of openATV images find it), 2 the raw kernel, 3 ext4 data with the slots,
and optionally 4 ext4 "hdd" (media disk). The eMMC (Android) is only ever read.
"""
import ctypes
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


# ---------------------------------------------------------------- the data partition grows

# The image file holds a data partition just large enough for the system (written in a minute).
# The first start enlarges it: to 8 GB, or to the whole medium if less than 2 GB would be left
# for the media partition (x5m-hdd makes that one from the rest).
DATA_SECTORS = 8 * 1024 * 1024 * 2
MEDIA_MIN = 2 * 1024 * 1024 * 2
ALIGN = 2048
BLKPG = 0x1269
BLKPG_RESIZE_PARTITION = 3


def dataTarget(start, size, end):
	"""New size of the data partition (sectors) on a medium of end sectors."""
	last = start + DATA_SECTORS
	if end - last < MEDIA_MIN:
		last = min(end, 0xFFFFFFFF)
	return max(size, (last - start) // ALIGN * ALIGN)


def growPartition(disk, part, log=print):
	"""Enlarges partition 3 in the partition table: one sector with one new number, written at
	once. Nothing else is touched, an interrupted start leaves the old or the new table."""
	if disk == emmcDisk() or os.path.exists(f"/dev/{disk}boot0") or partitionOf(disk, 4):
		return False
	start, size = int(read(os.path.join(BLOCK, part, "start"), "0")), sectors(part)
	target = dataTarget(start, size, sectors(disk))
	if not start or target - size < ALIGN * 16:
		return False
	fd = os.open("/dev/" + disk, os.O_RDWR | os.O_SYNC)
	try:
		mbr = bytearray(os.pread(fd, 512, 0))
		entry = 446 + 2 * 16
		kind = mbr[entry + 4]
		if mbr[510:512] != b"\x55\xaa" or kind != 0x83 or struct.unpack_from("<II", mbr, entry + 8) != (start, size) or any(mbr[494:510]):
			log(f"grow: the partition table of {disk} is not the one of the image, kept")
			return False
		mbr[entry + 5:entry + 8] = b"\xfe\xff\xff"
		struct.pack_into("<I", mbr, entry + 12, target)
		if os.pwrite(fd, bytes(mbr), 0) != 512:
			raise OSError("partition table not written")
		os.fsync(fd)
		info = ctypes.create_string_buffer(struct.pack("qqi64s64s4x", start * 512, target * 512, 3, b"", b""))
		fcntl.ioctl(fd, BLKPG, struct.pack("iiiP", BLKPG_RESIZE_PARTITION, 0, 152, ctypes.addressof(info)))
	finally:
		os.close(fd)
	end = time.monotonic() + 20  # udev may read the table again: the partition is gone for a moment
	while (sectors(part) != target or not os.path.exists("/dev/" + part)) and time.monotonic() < end:
		time.sleep(0.1)
	log(f"grow: {part} {size // 2048} -> {sectors(part) // 2048} MiB")
	return True


def filesystemSmaller(node, part):
	"""True if the ext4 file system ends well before its partition."""
	with open(node, "rb") as f:
		f.seek(1024)
		sb = f.read(1024)
	if sb[56:58] != b"\x53\xef":
		return False
	blocks = struct.unpack_from("<I", sb, 4)[0]
	if struct.unpack_from("<I", sb, 96)[0] & 0x80:  # 64bit
		blocks |= struct.unpack_from("<I", sb, 0x150)[0] << 32
	return blocks * ((1024 << struct.unpack_from("<I", sb, 24)[0]) // 512) + 64 * 2048 < sectors(part)


def growFilesystem(node, log=print):
	"""Enlarges the mounted ext4 to its partition (online: the kernel does it, journaled)."""
	result = subprocess.run(["resize2fs", node], capture_output=True, text=True)
	log(f"grow: resize2fs {node}: rc {result.returncode} {(result.stderr or result.stdout).strip()[-160:]}")
	return result.returncode == 0
