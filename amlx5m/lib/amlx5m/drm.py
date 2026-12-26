# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Minimal KMS access through libdrm: modes, a dumb buffer and the OSD plane.

The boot menu never uses /dev/fb0. On S905X5M the fbdev buffer follows the mode U-Boot
left (3840x2160 on a 4K setting) and the OSD does not show it, so the menu stayed black.
Here the menu draws into its own small buffer and the OSD plane scales it to whatever
mode the output runs in.
"""
import ctypes as C
import fcntl
import mmap
import os
import struct

DRM_CLIENT_CAP_UNIVERSAL_PLANES = 2
DRM_CLIENT_CAP_ATOMIC = 3
DRM_MODE_ATOMIC_ALLOW_MODESET = 0x400
DRM_MODE_CONNECTED = 1
DRM_PLANE_TYPE_PRIMARY = 1
DRM_FORMAT_XRGB8888 = 0x34325258  # "XR24"
DRM_MODE_TYPE_PREFERRED = 1 << 3

# ioctl numbers (asm-generic, 'd' = 0x64)
DRM_IOCTL_MODE_CREATE_DUMB = 0xC02064B2   # struct drm_mode_create_dumb, 32 bytes
DRM_IOCTL_MODE_MAP_DUMB = 0xC01064B3      # struct drm_mode_map_dumb, 16 bytes
DRM_IOCTL_MODE_DESTROY_DUMB = 0xC00464B4  # struct drm_mode_destroy_dumb, 4 bytes


class ModeInfo(C.Structure):
	_fields_ = [("clock", C.c_uint32),
	            ("hdisplay", C.c_uint16), ("hsync_start", C.c_uint16), ("hsync_end", C.c_uint16),
	            ("htotal", C.c_uint16), ("hskew", C.c_uint16),
	            ("vdisplay", C.c_uint16), ("vsync_start", C.c_uint16), ("vsync_end", C.c_uint16),
	            ("vtotal", C.c_uint16), ("vscan", C.c_uint16),
	            ("vrefresh", C.c_uint32), ("flags", C.c_uint32), ("type", C.c_uint32),
	            ("name", C.c_char * 32)]


class Resources(C.Structure):
	_fields_ = [("count_fbs", C.c_int), ("fbs", C.POINTER(C.c_uint32)),
	            ("count_crtcs", C.c_int), ("crtcs", C.POINTER(C.c_uint32)),
	            ("count_connectors", C.c_int), ("connectors", C.POINTER(C.c_uint32)),
	            ("count_encoders", C.c_int), ("encoders", C.POINTER(C.c_uint32)),
	            ("min_width", C.c_uint32), ("max_width", C.c_uint32),
	            ("min_height", C.c_uint32), ("max_height", C.c_uint32)]


class Connector(C.Structure):
	_fields_ = [("connector_id", C.c_uint32), ("encoder_id", C.c_uint32),
	            ("connector_type", C.c_uint32), ("connector_type_id", C.c_uint32),
	            ("connection", C.c_int), ("mmWidth", C.c_uint32), ("mmHeight", C.c_uint32),
	            ("subpixel", C.c_int),
	            ("count_modes", C.c_int), ("modes", C.POINTER(ModeInfo)),
	            ("count_props", C.c_int), ("props", C.POINTER(C.c_uint32)), ("prop_values", C.POINTER(C.c_uint64)),
	            ("count_encoders", C.c_int), ("encoders", C.POINTER(C.c_uint32))]


class Encoder(C.Structure):
	_fields_ = [("encoder_id", C.c_uint32), ("encoder_type", C.c_uint32), ("crtc_id", C.c_uint32),
	            ("possible_crtcs", C.c_uint32), ("possible_clones", C.c_uint32)]


class Crtc(C.Structure):
	_fields_ = [("crtc_id", C.c_uint32), ("buffer_id", C.c_uint32),
	            ("x", C.c_uint32), ("y", C.c_uint32), ("width", C.c_uint32), ("height", C.c_uint32),
	            ("mode_valid", C.c_int), ("mode", ModeInfo), ("gamma_size", C.c_int)]


class PlaneResources(C.Structure):
	_fields_ = [("count_planes", C.c_uint32), ("planes", C.POINTER(C.c_uint32))]


class Plane(C.Structure):
	_fields_ = [("count_formats", C.c_uint32), ("formats", C.POINTER(C.c_uint32)),
	            ("plane_id", C.c_uint32), ("crtc_id", C.c_uint32), ("fb_id", C.c_uint32),
	            ("crtc_x", C.c_uint32), ("crtc_y", C.c_uint32), ("x", C.c_uint32), ("y", C.c_uint32),
	            ("possible_crtcs", C.c_uint32), ("gamma_size", C.c_uint32)]


class ObjectProperties(C.Structure):
	_fields_ = [("count_props", C.c_uint32), ("props", C.POINTER(C.c_uint32)), ("prop_values", C.POINTER(C.c_uint64))]


class Property(C.Structure):
	_fields_ = [("prop_id", C.c_uint32), ("flags", C.c_uint32), ("name", C.c_char * 32),
	            ("count_values", C.c_int), ("values", C.POINTER(C.c_uint64)),
	            ("count_enums", C.c_int), ("enums", C.c_void_p),
	            ("count_blobs", C.c_int), ("blob_ids", C.POINTER(C.c_uint32))]


DRM_MODE_OBJECT_CRTC = 0xCCCCCCCC
DRM_MODE_OBJECT_CONNECTOR = 0xC0C0C0C0
DRM_MODE_OBJECT_PLANE = 0xEEEEEEEE


def _lib():
	lib = C.CDLL("libdrm.so.2", use_errno=True)
	sig = {
		"drmSetClientCap": ([C.c_int, C.c_uint64, C.c_uint64], C.c_int),
		"drmSetMaster": ([C.c_int], C.c_int),
		"drmDropMaster": ([C.c_int], C.c_int),
		"drmModeGetResources": ([C.c_int], C.POINTER(Resources)),
		"drmModeFreeResources": ([C.POINTER(Resources)], None),
		"drmModeGetConnector": ([C.c_int, C.c_uint32], C.POINTER(Connector)),
		"drmModeFreeConnector": ([C.POINTER(Connector)], None),
		"drmModeGetEncoder": ([C.c_int, C.c_uint32], C.POINTER(Encoder)),
		"drmModeFreeEncoder": ([C.POINTER(Encoder)], None),
		"drmModeGetCrtc": ([C.c_int, C.c_uint32], C.POINTER(Crtc)),
		"drmModeFreeCrtc": ([C.POINTER(Crtc)], None),
		"drmModeGetPlaneResources": ([C.c_int], C.POINTER(PlaneResources)),
		"drmModeFreePlaneResources": ([C.POINTER(PlaneResources)], None),
		"drmModeGetPlane": ([C.c_int, C.c_uint32], C.POINTER(Plane)),
		"drmModeFreePlane": ([C.POINTER(Plane)], None),
		"drmModeObjectGetProperties": ([C.c_int, C.c_uint32, C.c_uint32], C.POINTER(ObjectProperties)),
		"drmModeFreeObjectProperties": ([C.POINTER(ObjectProperties)], None),
		"drmModeGetProperty": ([C.c_int, C.c_uint32], C.POINTER(Property)),
		"drmModeFreeProperty": ([C.POINTER(Property)], None),
		"drmModeAddFB": ([C.c_int, C.c_uint32, C.c_uint32, C.c_uint8, C.c_uint8, C.c_uint32, C.c_uint32, C.POINTER(C.c_uint32)], C.c_int),
		"drmModeRmFB": ([C.c_int, C.c_uint32], C.c_int),
		"drmModeSetPlane": ([C.c_int] + [C.c_uint32] * 3 + [C.c_uint32] + [C.c_int32] * 2 + [C.c_uint32] * 2 + [C.c_uint32] * 4, C.c_int),
		"drmModeCreatePropertyBlob": ([C.c_int, C.c_void_p, C.c_size_t, C.POINTER(C.c_uint32)], C.c_int),
		"drmModeDestroyPropertyBlob": ([C.c_int, C.c_uint32], C.c_int),
		"drmModeAtomicAlloc": ([], C.c_void_p),
		"drmModeAtomicFree": ([C.c_void_p], None),
		"drmModeAtomicAddProperty": ([C.c_void_p, C.c_uint32, C.c_uint32, C.c_uint64], C.c_int),
		"drmModeAtomicCommit": ([C.c_int, C.c_void_p, C.c_uint32, C.c_void_p], C.c_int),
	}
	for name, (args, result) in sig.items():
		function = getattr(lib, name)
		function.argtypes, function.restype = args, result
	return lib


class DrmError(OSError):
	pass


def modeName(mode):
	return mode.name.split(b"\0")[0].decode("ascii", "replace")


class Output:
	"""The HDMI output: connector, CRTC and OSD plane of card0."""

	def __init__(self, path="/dev/dri/card0", log=print):
		self.log = log
		self.lib = _lib()
		self.fd = os.open(path, os.O_RDWR | os.O_CLOEXEC)
		self.master = self.lib.drmSetMaster(self.fd) == 0
		self.lib.drmSetClientCap(self.fd, DRM_CLIENT_CAP_UNIVERSAL_PLANES, 1)
		self.atomic = self.lib.drmSetClientCap(self.fd, DRM_CLIENT_CAP_ATOMIC, 1) == 0
		self.connector = self.crtc = self.plane = None
		self.modes = []
		self.current = None  # (name, width, height) of the running mode, None if the CRTC is off
		self._find()

	def close(self):
		if self.fd is not None:
			if self.master:
				self.lib.drmDropMaster(self.fd)
			os.close(self.fd)
			self.fd = None

	# -- discovery

	def _find(self):
		res = self.lib.drmModeGetResources(self.fd)
		if not res:
			raise DrmError(C.get_errno(), "drmModeGetResources")
		try:
			r = res.contents
			crtcs = [r.crtcs[i] for i in range(r.count_crtcs)]
			for i in range(r.count_connectors):
				conn = self.lib.drmModeGetConnector(self.fd, r.connectors[i])
				if not conn:
					continue
				c = conn.contents
				# HDMI-A is type 11. A connected one wins; else the first HDMI (no EDID yet).
				if c.connector_type == 11 and (self.connector is None or c.connection == DRM_MODE_CONNECTED):
					self.connector = c.connector_id
					self.connection = c.connection
					self.modes = [ModeInfo.from_buffer_copy(c.modes[m]) for m in range(c.count_modes)]
					self.encoder = c.encoder_id or (c.encoders[0] if c.count_encoders else 0)
				self.lib.drmModeFreeConnector(conn)
			if self.connector is None:
				raise DrmError(0, "no HDMI connector")
			self.crtc = 0
			if self.encoder:
				enc = self.lib.drmModeGetEncoder(self.fd, self.encoder)
				if enc:
					self.crtc = enc.contents.crtc_id
					if not self.crtc:
						possible = enc.contents.possible_crtcs
						self.crtc = next((crtcs[b] for b in range(len(crtcs)) if possible >> b & 1), 0)
					self.lib.drmModeFreeEncoder(enc)
			if not self.crtc and crtcs:
				self.crtc = crtcs[0]
			self.crtcIndex = crtcs.index(self.crtc) if self.crtc in crtcs else 0
		finally:
			self.lib.drmModeFreeResources(res)
		crtc = self.lib.drmModeGetCrtc(self.fd, self.crtc)
		if crtc:
			c = crtc.contents
			if c.mode_valid:
				self.current = (modeName(c.mode), c.mode.hdisplay, c.mode.vdisplay)
			self.lib.drmModeFreeCrtc(crtc)
		self.plane = self._primaryPlane()

	def _primaryPlane(self):
		pres = self.lib.drmModeGetPlaneResources(self.fd)
		if not pres:
			return None
		found = None
		try:
			for i in range(pres.contents.count_planes):
				pid = pres.contents.planes[i]
				pl = self.lib.drmModeGetPlane(self.fd, pid)
				if not pl:
					continue
				usable = pl.contents.possible_crtcs >> self.crtcIndex & 1
				self.lib.drmModeFreePlane(pl)
				if usable and self.properties(pid, DRM_MODE_OBJECT_PLANE).get("type", (0, 0))[1] == DRM_PLANE_TYPE_PRIMARY:
					found = pid
					break
		finally:
			self.lib.drmModeFreePlaneResources(pres)
		return found

	def properties(self, objectId, objectType):
		"""{name: (property id, value)} of a KMS object."""
		result = {}
		props = self.lib.drmModeObjectGetProperties(self.fd, objectId, objectType)
		if not props:
			return result
		try:
			p = props.contents
			for i in range(p.count_props):
				prop = self.lib.drmModeGetProperty(self.fd, p.props[i])
				if prop:
					name = prop.contents.name.split(b"\0")[0].decode("ascii", "replace")
					result[name] = (prop.contents.prop_id, p.prop_values[i])
					self.lib.drmModeFreeProperty(prop)
		finally:
			self.lib.drmModeFreeObjectProperties(props)
		return result

	def findMode(self, name):
		for mode in self.modes:
			if modeName(mode) == name:
				return mode
		return None

	def pickMode(self, wanted=None):
		"""The mode to show the menu in: the wanted one (U-Boot's), the running one, or the best
		ordinary one of the TV (at most 60 Hz: some TVs list 1920x1080p120hz first)."""
		for name in (wanted, self.current[0] if self.current else None):
			if name and self.findMode(name):
				return self.findMode(name)
		ordinary = [m for m in self.modes if 0 < m.vrefresh <= 60 and m.vdisplay in (2160, 1080, 720, 576, 480)]
		if not ordinary:
			return self.modes[0] if self.modes else None
		preferred = [m for m in ordinary if m.type & DRM_MODE_TYPE_PREFERRED]
		pool = preferred or ordinary
		return max(pool, key=lambda m: (m.vdisplay if m.vdisplay <= 1080 else 1080, m.vrefresh in (50, 60), m.vrefresh))

	# -- buffers

	def dumbBuffer(self, width, height):
		"""(fb id, handle, pitch, mmap) of a new XRGB8888 buffer."""
		create = bytearray(struct.pack("<IIIIIIQ", height, width, 32, 0, 0, 0, 0))
		fcntl.ioctl(self.fd, DRM_IOCTL_MODE_CREATE_DUMB, create)
		_, _, _, _, handle, pitch, size = struct.unpack("<IIIIIIQ", create)
		fb = C.c_uint32()
		if self.lib.drmModeAddFB(self.fd, width, height, 24, 32, pitch, handle, C.byref(fb)):
			raise DrmError(C.get_errno(), "drmModeAddFB")
		mapping = bytearray(struct.pack("<IIQ", handle, 0, 0))
		fcntl.ioctl(self.fd, DRM_IOCTL_MODE_MAP_DUMB, mapping)
		offset = struct.unpack("<IIQ", mapping)[2]
		memory = mmap.mmap(self.fd, size, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE, offset=offset)
		return fb.value, handle, pitch, memory

	def freeBuffer(self, fb, handle, memory):
		memory.close()
		self.lib.drmModeRmFB(self.fd, fb)
		fcntl.ioctl(self.fd, DRM_IOCTL_MODE_DESTROY_DUMB, struct.pack("<I", handle))

	# -- showing a buffer

	def show(self, fb, width, height, mode):
		"""Shows buffer fb (width x height) scaled to the whole output in mode. Returns how.

		One atomic commit sets connector, mode and plane together: at boot the CRTC still
		runs U-Boot's setup (its logo buffer on the OSD) and a plain setplane is not shown
		there. setplane is the fallback for a kernel without atomic KMS."""
		w, h = mode.hdisplay, mode.vdisplay
		if self.atomic:
			try:
				return self._atomic(fb, width, height, mode)
			except DrmError as error:
				self.log(f"drm: atomic commit failed ({error}), trying setplane")
		if self.plane and self.lib.drmModeSetPlane(self.fd, self.plane, self.crtc, fb, 0, 0, 0, w, h,
		                                           0, 0, width << 16, height << 16) == 0:
			self.current = (modeName(mode), w, h)
			return "setplane"
		raise DrmError(C.get_errno(), "cannot show the menu buffer")

	def _atomic(self, fb, width, height, mode):
		w, h = mode.hdisplay, mode.vdisplay
		if self.current and self.current[0] == modeName(mode):
			# The output already runs this mode (U-Boot set it): only the plane changes.
			# A modeset of the same mode re-trains HDMI and costs about 6 s.
			try:
				self._commit(fb, width, height, w, h, None)
				return "atomic plane"
			except DrmError as error:
				self.log(f"drm: plane-only commit failed ({error}), full modeset")
		blob = C.c_uint32()
		if self.lib.drmModeCreatePropertyBlob(self.fd, C.byref(mode), C.sizeof(ModeInfo), C.byref(blob)):
			raise DrmError(C.get_errno(), "mode blob")
		try:
			self._commit(fb, width, height, w, h, blob.value)
		finally:
			self.lib.drmModeDestroyPropertyBlob(self.fd, blob.value)
		self.current = (modeName(mode), w, h)
		return "atomic modeset"

	def _commit(self, fb, width, height, w, h, modeBlob):
		"""One atomic commit: the plane shows fb scaled to w x h; with modeBlob also the mode."""
		req = self.lib.drmModeAtomicAlloc()
		try:
			plane = self.properties(self.plane, DRM_MODE_OBJECT_PLANE)
			add = self.lib.drmModeAtomicAddProperty
			if modeBlob is not None:
				conn = self.properties(self.connector, DRM_MODE_OBJECT_CONNECTOR)
				crtc = self.properties(self.crtc, DRM_MODE_OBJECT_CRTC)
				add(req, self.connector, conn["CRTC_ID"][0], self.crtc)
				add(req, self.crtc, crtc["MODE_ID"][0], modeBlob)
				add(req, self.crtc, crtc["ACTIVE"][0], 1)
			for name, value in (("FB_ID", fb), ("CRTC_ID", self.crtc), ("SRC_X", 0), ("SRC_Y", 0),
			                    ("SRC_W", width << 16), ("SRC_H", height << 16),
			                    ("CRTC_X", 0), ("CRTC_Y", 0), ("CRTC_W", w), ("CRTC_H", h)):
				add(req, self.plane, plane[name][0], value)
			flags = DRM_MODE_ATOMIC_ALLOW_MODESET if modeBlob is not None else 0
			if self.lib.drmModeAtomicCommit(self.fd, req, flags, None):
				raise DrmError(C.get_errno(), "atomic commit")
		finally:
			self.lib.drmModeAtomicFree(req)

	def shownBuffer(self):
		"""The buffer the OSD plane shows now (0: none)."""
		plane = self.lib.drmModeGetPlane(self.fd, self.plane)
		if not plane:
			return 0
		fb = plane.contents.fb_id
		self.lib.drmModeFreePlane(plane)
		return fb

	def flip(self, fb, width, height):
		"""Shows another buffer of the same size in the running mode."""
		_, w, h = self.current
		return self.lib.drmModeSetPlane(self.fd, self.plane, self.crtc, fb, 0, 0, 0, w, h,
		                                0, 0, width << 16, height << 16)
