# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Read-only access to the box's Android on the eMMC.

The video decoder of S905X5M runs only through the secure OS (BL32): its trusted
applications and the signed decoder firmware belong to each box's own Android build.
They are copied, once per eMMC, to amlx5m/tee/ on the boot partition, where the
Enigma2 slots load them (x5m-base: video-init.py). The box's model goes to amlx5m/android.txt.

Android 11+ keeps vendor inside the logical partition "super" (liblp, AOSP's format);
on A/B boxes the active slot comes from the vendor U-Boot environment.

The way to Android's files (vendor in super, the active slot, a read-only loop device, the
TEE files to copy) follows the boot system of openATV's SD card images for these SoCs
(GPL-3.0-only), whose boot menu does the same.
"""
import fcntl
import glob
import os
import shutil
import struct
import zlib

from . import storage

EXCHANGE = "amlx5m"           # folder on the boot partition shared with the Enigma2 slots
TEE_DIR = "tee"
TEE_VERSION = "amlx5m-1"      # bumped when more files are copied: the folder is filled again
FILES = {                     # path in Android's vendor file system -> name in amlx5m/tee
	"lib/firmware/video/video_ucode.bin": "video_ucode.bin",
	"lib/firmware/mali_csffw.bin": "mali_csffw.bin",
}
TA_DIR = "lib/teetz"
PROPS = ("manufacturer", "brand", "model", "device")

ENV_SIZES = (0x10000, 0x8000, 0x20000, 0x4000, 0x40000, 0x2000)
LP_GEOMETRY_MAGIC = 0x616C4467
LP_HEADER_MAGIC = 0x414C5030

LOOP_SET_FD, LOOP_CLR_FD, LOOP_SET_STATUS64, LOOP_CTL_GET_FREE = 0x4C00, 0x4C01, 0x4C04, 0x4C82
LO_FLAGS_READ_ONLY = 1


def node(name):
	return "/dev/" + name


def emmcCid():
	disk = storage.emmcDisk()
	return storage.read(os.path.join(storage.BLOCK, disk, "device", "cid")).lower() if disk else ""


def ubootEnv():
	"""{name: value} of the vendor U-Boot environment (eMMC partition "env"), {} if unreadable."""
	path = node("env")
	if not os.path.exists(path):
		return {}
	with open(path, "rb") as f:
		raw = f.read(max(ENV_SIZES))
	if len(raw) < 8:
		return {}
	stored = struct.unpack_from("<I", raw)[0]
	for size in ENV_SIZES:
		if size <= len(raw) and zlib.crc32(raw[4:size]) == stored:
			pairs = {}
			for entry in raw[4:size].split(b"\0\0", 1)[0].split(b"\0"):
				if b"=" in entry:
					key, value = entry.split(b"=", 1)
					pairs[key.decode("latin-1")] = value.decode("latin-1")
			return pairs
	return {}


def superExtents(path, names, metadataSlot):
	"""[(byte offset, size)] of the first of names inside a liblp "super" partition, or None.
	Only plain linear extents on super itself are accepted."""
	with open(path, "rb") as f:
		f.seek(4096)
		geometry = f.read(4096)
		if struct.unpack_from("<I", geometry)[0] != LP_GEOMETRY_MAGIC:
			return None
		maxSize, slotCount = struct.unpack_from("<II", geometry, 40)
		f.seek(4096 + 2 * 4096 + maxSize * min(metadataSlot, max(slotCount - 1, 0)))
		metadata = f.read(maxSize)
	magic, _, _, headerSize = struct.unpack_from("<IHHI", metadata)
	if magic != LP_HEADER_MAGIC:
		return None
	pOff, pNum, pSize = struct.unpack_from("<III", metadata, 80)
	eOff, eNum, eSize = struct.unpack_from("<III", metadata, 92)
	tables = metadata[headerSize:]
	extents = [struct.unpack_from("<QIQI", tables, eOff + i * eSize) for i in range(eNum)]
	found = {}
	for i in range(pNum):
		entry = tables[pOff + i * pSize:pOff + (i + 1) * pSize]
		name = entry[:36].split(b"\0")[0].decode("ascii", "replace")
		if name in names:
			first, count = struct.unpack_from("<II", entry, 40)
			mine = extents[first:first + count]
			# (sectors, target type 0 = linear, target data = start sector, source 0 = super)
			if mine and all(kind == 0 and source == 0 for _, kind, _, source in mine):
				found[name] = [(start * 512, count512 * 512) for count512, _, start, _ in mine]
	for name in names:
		if name in found:
			return found[name]
	return None


def vendorSource(log=print):
	"""(device, [(offset, size)]) of Android's vendor file system, or None."""
	slot = ubootEnv().get("active_slot", "")
	slot = slot if slot in ("_a", "_b") else ""
	names = ["vendor"] + [f"vendor{s}" for s in dict.fromkeys(x for x in (slot, "_a", "_b") if x)]
	for name in names:
		if os.path.exists(node(name)):
			return node(name), [(0, storage.sectors(name) * 512)]
	if os.path.exists(node("super")):
		extents = superExtents(node("super"), names, 1 if slot == "_b" else 0)
		if extents:
			log(f"android: vendor in super, {len(extents)} piece(s), active slot {slot or '-'}")
			return node("super"), extents
	return None


class ReadOnlyLoop:
	"""A read-only loop device over [(offset, size)] of a block device. Several pieces are
	joined in RAM first (the eMMC itself is only read)."""

	def __init__(self, path, pieces, tmp="/run/amlx5m/vendor.img"):
		self.path, self.pieces, self.tmp = path, pieces, tmp
		self.loop = self.source = None
		self.joined = False

	def __enter__(self):
		path, offset, size = self.path, self.pieces[0][0], self.pieces[0][1]
		if len(self.pieces) > 1:
			with open(self.path, "rb") as src, open(self.tmp, "wb") as dst:
				for off, length in self.pieces:
					src.seek(off)
					while length:
						chunk = src.read(min(length, 1 << 20))
						if not chunk:
							raise OSError("short read of super")
						dst.write(chunk)
						length -= len(chunk)
			path, offset, size, self.joined = self.tmp, 0, sum(n for _, n in self.pieces), True
		control = os.open("/dev/loop-control", os.O_RDONLY)
		try:
			number = fcntl.ioctl(control, LOOP_CTL_GET_FREE)
		finally:
			os.close(control)
		self.name = f"/dev/loop{number}"
		self.source = os.open(path, os.O_RDONLY)
		self.loop = os.open(self.name, os.O_RDONLY)
		fcntl.ioctl(self.loop, LOOP_SET_FD, self.source)
		info = struct.pack("<QQQQQIIII64s64s32sQQ", 0, 0, 0, offset, size, 0, 0, 0, LO_FLAGS_READ_ONLY, b"", b"", b"", 0, 0)
		try:
			fcntl.ioctl(self.loop, LOOP_SET_STATUS64, info)
		except OSError:
			fcntl.ioctl(self.loop, LOOP_CLR_FD, 0)
			raise
		return self.name

	def __exit__(self, *_):
		if self.loop is not None:
			try:
				fcntl.ioctl(self.loop, LOOP_CLR_FD, 0)
			except OSError:
				pass
			os.close(self.loop)
		if self.source is not None:
			os.close(self.source)
		if self.joined and os.path.exists(self.tmp):
			os.remove(self.tmp)


def readProps(path):
	props = {}
	for line in storage.read(path).splitlines():
		if "=" in line and not line.startswith("#"):
			key, value = line.split("=", 1)
			props[key.strip()] = value.strip()
	return props


def exported(bootRoot):
	"""True when amlx5m/tee/ already holds the files of this box's eMMC."""
	cid = emmcCid()
	tee = os.path.join(bootRoot, EXCHANGE, TEE_DIR)
	return bool(cid) and storage.read(os.path.join(tee, "cid.txt")) == f"{cid} {TEE_VERSION}" and \
		os.path.isfile(os.path.join(tee, "video_ucode.bin"))


def export(bootRoot, log=print, force=False):
	"""Copies the video firmware, trusted applications and GPU firmware of this box's Android
	to amlx5m/tee/, and its model to amlx5m/android.txt. Skipped when done for this eMMC."""
	cid = emmcCid()
	if not cid:
		log("android: no eMMC, nothing to export")
		return False
	exchange = os.path.join(bootRoot, EXCHANGE)
	tee = os.path.join(exchange, TEE_DIR)
	stamp = f"{cid} {TEE_VERSION}"
	if not force and storage.read(os.path.join(tee, "cid.txt")) == stamp and os.path.isfile(os.path.join(tee, "video_ucode.bin")):
		return True
	source = vendorSource(log)
	if not source:
		log("android: no vendor partition found")
		return False
	mountPoint = "/run/amlx5m/vendor"
	with ReadOnlyLoop(*source) as loop:
		kind = storage.blkid(loop, "TYPE")
		if kind not in ("ext4", "erofs"):
			log(f"android: vendor file system '{kind}' not supported")
			return False
		with storage.Mounted(loop, mountPoint, kind, "ro,noload" if kind == "ext4" else "ro"):
			apps = sorted(glob.glob(os.path.join(mountPoint, TA_DIR, "*.ta")))
			firmware = os.path.join(mountPoint, "lib/firmware/video/video_ucode.bin")
			if not apps or not os.path.isfile(firmware):
				log("android: no video firmware or trusted applications in vendor")
				return False
			os.makedirs(exchange, exist_ok=True)
			shutil.rmtree(tee, ignore_errors=True)
			os.makedirs(tee)
			copied = []
			for rel, name in FILES.items():
				src = os.path.join(mountPoint, rel)
				if os.path.isfile(src):
					shutil.copyfile(src, os.path.join(tee, name))
					copied.append(name)
			for app in apps:
				shutil.copyfile(app, os.path.join(tee, os.path.basename(app)))
			props = readProps(os.path.join(mountPoint, "build.prop"))
			info = {k: props.get(f"ro.product.vendor.{k}") or props.get(f"ro.product.{k}", "") for k in PROPS}
			info["cid"] = cid
			storage.write(os.path.join(exchange, "android.txt"), "".join(f"{k}={v}\n" for k, v in info.items()))
			storage.write(os.path.join(tee, "cid.txt"), stamp + "\n")
			log(f"android: {', '.join(copied)} and {len(apps)} trusted applications from {source[0]}")
	os.sync()
	return True
