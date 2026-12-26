# SPDX-License-Identifier: GPL-3.0-only
# X5M screenshots with the video (amvideocap). Copyright 2026 FARES3NZI.
FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"
SRC_URI:append:x5m = " file://0001-x5m-uhd-hevc-from-the-stream.patch"
PR:append:x5m = ".1"
# UHD and HEVC pictures come from the stream of the channel.
RDEPENDS:${PN}:append:x5m = " ffmpeg"
PACKAGE_ARCH:x5m = "${MACHINE_ARCH}"
do_install:append:x5m() {
	mv ${D}${bindir}/grab ${D}${bindir}/grab.bin
	printf '#!/bin/sh\n# X5M: screenshots with the video on the S905X5M, see libx5m-grab.so\nLD_PRELOAD=/usr/lib/x5m/libx5m-grab.so exec /usr/bin/grab.bin "$@"\n' > ${D}${bindir}/grab
	chmod 0755 ${D}${bindir}/grab
}
