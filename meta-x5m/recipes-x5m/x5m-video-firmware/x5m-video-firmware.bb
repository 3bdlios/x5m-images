# SPDX-License-Identifier: GPL-3.0-only
# Copyright 2026 FARES3NZI (recipe). The files are Amlogic's and OP-TEE's, as shipped for S905X5M.
SUMMARY = "S905X5M video decoder firmware and its TEE loader"
DESCRIPTION = "Signed video firmware, its trusted application and the TEE client tools that load it \
(used by /usr/lib/x5m/video-init.py of x5m-base)."
LICENSE = "CLOSED"
PACKAGE_ARCH = "${MACHINE_ARCH}"
COMPATIBLE_MACHINE = "^x5m$"
PV = "20261216"

SRC_URI = "file://526fc4fc-7ee6-4a12-96e3-83da9565bce8.ta file://libteec.so.1.0.0 file://libtee_preload_fw.so \
    file://tee_preload_fw file://tee-supplicant file://video_ucode.bin"
S = "${UNPACKDIR}"
T5 = "${libdir}/x5m/tee"

do_install() {
	install -d ${D}${T5}
	install -m 0644 ${S}/526fc4fc-7ee6-4a12-96e3-83da9565bce8.ta ${S}/libteec.so.1.0.0 ${S}/libtee_preload_fw.so ${S}/video_ucode.bin ${D}${T5}/
	install -m 0755 ${S}/tee_preload_fw ${S}/tee-supplicant ${D}${T5}/
}

FILES:${PN} = "${T5}"
# run in a chroot of their own (video-init.py): nothing of the image links against them
PRIVATE_LIBS = "libteec.so.1 libtee_preload_fw.so"
INSANE_SKIP:${PN} = "already-stripped ldflags file-rdeps libdir dev-so"
