# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Installing a new amlx5m boot image: from the recovery, from Enigma2 (amlx5m-update and
the amlx5m-boot package) or by hand.

One boot image (kernel + initramfs, Android boot image v0) goes to three places:
  amlx5m/kernel.img    what aml_autoscript / cfgload start (the old one stays as
                       amlx5m/kernel-prev.img: the script falls back to it)
  recovery.img         the same with the load addresses of the vendor update mode
  partition 2          the raw kernel partition (Enigma2's MultiBoot and ofgwrite)
Nothing is written before the image is checked: header, SHA-1 id, amlx5m marker, size.
Each file is written under a temporary name and renamed: a power cut leaves the old one.

The image's version is in the header's name field: "amlx5m 1.2.3".
"""
import hashlib
import os
import re
import struct

PAGE = 2048
KERNEL_PART_BYTES = 64 * 1024 * 1024
KERNEL_ADDRESSES = (0x2000000, 0x1000000)
RECOVERY_ADDRESSES = (0x10000000, 0x18000000)
SYSTEM = "amlx5m"


class ImageError(ValueError):
	pass


def _pad(n):
	return -(-n // PAGE) * PAGE


def parse(data):
	"""{kernel, ramdisk, second sizes, page, name, cmdline, id} of a boot image, ImageError if
	it is not a whole amlx5m boot image with a right SHA-1 id."""
	if len(data) < PAGE or data[:8] != b"ANDROID!":
		raise ImageError("not an Android boot image")
	kernel, kaddr, ramdisk, raddr, second, _, _, page = struct.unpack_from("<8I", data, 8)
	if page != PAGE:
		raise ImageError(f"page size {page}")
	name = data[48:64].split(b"\0")[0].decode("ascii", "replace")
	cmdline = data[64:576].split(b"\0")[0].decode("ascii", "replace")
	stored = bytes(data[576:596])
	need = PAGE + _pad(kernel) + _pad(ramdisk) + _pad(second)
	if len(data) < need:
		raise ImageError(f"short image: {len(data)} of {need} bytes")
	if need > KERNEL_PART_BYTES:
		raise ImageError(f"{need} bytes do not fit the kernel partition")
	sha = hashlib.sha1()
	offset = PAGE
	for size in (kernel, ramdisk, second):
		sha.update(data[offset:offset + size])
		sha.update(struct.pack("<I", size))
		offset += _pad(size)
	if sha.digest() != stored:
		raise ImageError("SHA-1 id does not match: damaged image")
	if "amlx5m=1" not in cmdline.split():
		raise ImageError("not an amlx5m boot image")
	return {"kernel": kernel, "ramdisk": ramdisk, "second": second, "size": need, "name": name,
	        "cmdline": cmdline, "id": stored.hex(), "addresses": (kaddr, raddr)}


def version(data):
	"""The amlx5m version of a boot image ("1.2.3"), "" if it has none."""
	m = re.match(r"amlx5m (\S+)", parse(data)["name"])
	return m[1] if m else ""


def versionKey(text):
	return tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", text or "0"))


def withAddresses(data, addresses):
	"""The image with other load addresses (the SHA-1 id does not cover them)."""
	out = bytearray(data[:parse(data)["size"]])
	struct.pack_into("<I", out, 12, addresses[0])
	struct.pack_into("<I", out, 20, addresses[1])
	return bytes(out)


def _writeFile(path, data):
	tmp = path + ".new"
	with open(tmp, "wb") as f:
		f.write(data)
		f.flush()
		os.fsync(f.fileno())
	os.replace(tmp, path)


def _writePartition(device, data, chunk=1024 * 1024):
	"""Writes only the chunks that differ: less wear and less work for the flash."""
	with open(device, "r+b", buffering=0) as f:
		for at in range(0, len(data), chunk):
			part = data[at:at + chunk]
			f.seek(at)
			if f.read(len(part)) != part:
				f.seek(at)
				f.write(part)
		os.fsync(f.fileno())
		f.seek(0)
		back = f.read(len(data))
	if hashlib.sha256(back).digest() != hashlib.sha256(data).digest():
		raise OSError(f"{device}: read back differs")


def installed(bootRoot):
	"""Version and SHA-1 id of the image in amlx5m/kernel.img ("", "") if unreadable."""
	try:
		with open(os.path.join(bootRoot, SYSTEM, "kernel.img"), "rb") as f:
			data = f.read()
		info = parse(data)
		return version(data), info["id"]
	except (OSError, ImageError):
		return "", ""


# The device tree of the X5M image reserves 364 MB for the video decoders: two 2160p channels
# fill them. One number of it changes. Any other dtb.img stays as it is.
DTB_364 = "4e92883a2f67b076609af81325018e7774fabb1a90f7ce4bb37f8889b50d5eb9"
DTB_600 = "aec0588d3737aa2c73d12ac357ee2e956bb385938eeccbafaa10872c430c86c8"
DTB_SIZE_AT = 0x101f8
DTB_SIZE = 0x25800000


def moreVideoMemory(bootRoot, log=print, meminfo="/proc/meminfo"):
	"""600 MB for the video decoders on boxes with 4 GB. The old file stays as dtb-original.img.
	True if dtb.img was changed."""
	path = os.path.join(bootRoot, "dtb.img")
	try:
		with open(path, "rb") as f:
			old = f.read()
		with open(meminfo) as f:
			total = int(re.search(r"MemTotal:\s*(\d+)", f.read())[1])
	except (OSError, TypeError):
		return False
	if hashlib.sha256(old).hexdigest() != DTB_364 or total < 3 * 1024 * 1024:
		return False
	new = bytearray(old)
	struct.pack_into(">I", new, DTB_SIZE_AT, DTB_SIZE)
	if hashlib.sha256(new).hexdigest() != DTB_600:
		return False
	_writeFile(os.path.join(bootRoot, "dtb-original.img"), old)
	_writeFile(path, bytes(new))
	log("update: 600 MB for the video decoders (before: dtb-original.img)")
	return True


def install(bootRoot, kernelDevice, data, log=print):
	"""Installs a checked boot image. bootRoot: the writable boot partition; kernelDevice:
	partition 2 (/dev/sda2) or None. Returns the installed version."""
	info = parse(data)
	new = version(data)
	image = withAddresses(data, KERNEL_ADDRESSES)
	recovery = withAddresses(data, RECOVERY_ADDRESSES)
	folder = os.path.join(bootRoot, SYSTEM)
	os.makedirs(folder, exist_ok=True)
	current = os.path.join(folder, "kernel.img")
	previous = os.path.join(folder, "kernel-prev.img")
	if os.path.exists(current):
		try:
			with open(current, "rb") as f:
				old = f.read()
			parse(old)
			if old[:len(image)] != image:
				# Renamed, not copied (one write less); between the rename and the new
				# kernel.img the script starts kernel-prev.img.
				os.replace(current, previous)
				log(f"update: previous image {version(old) or '?'} kept as kernel-prev.img")
		except (OSError, ImageError) as error:
			log(f"update: the current image is not kept ({error})")
	_writeFile(current, image)
	_writeFile(os.path.join(bootRoot, "recovery.img"), recovery)
	# (the vendor update mode and the 4K boxes start recovery.img)
	if kernelDevice:
		_writePartition(kernelDevice, image)
	try:
		moreVideoMemory(bootRoot, log)
	except OSError as error:
		log(f"update: dtb.img stays as it is ({error})")
	os.sync()
	log(f"update: amlx5m {new or '?'} installed (id {info['id'][:12]})")
	return new


# ---------------------------------------------------------------- the X5M feed

FEED = "https://raw.githubusercontent.com/3bdlios/x5m-images/main/json/amlx5m.json"


def feedInfo(fetch):
	"""{version, date, url, sha256, size, notes} of the newest amlx5m in the X5M feed."""
	import json
	info = json.loads(fetch(FEED, limit=64 * 1024).decode())
	for key in ("version", "url", "sha256"):
		if not info.get(key):
			raise ValueError(f"feed: no {key}")
	return info


def download(info, fetch, progress=None):
	"""The boot image of a feed entry, checked against its SHA-256 and as a boot image."""
	data = fetch(info["url"], progress=progress)
	if hashlib.sha256(data).hexdigest() != info["sha256"].lower():
		raise ImageError("download does not match the SHA-256 of the feed")
	if version(data) != info["version"]:
		raise ImageError(f"download is version {version(data) or '?'}, the feed says {info['version']}")
	return data
