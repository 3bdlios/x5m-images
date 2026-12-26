# SPDX-License-Identifier: GPL-2.0-only
# X5M: openATV has no feed for this machine (404), and its x5m-feed.conf took the place of the
# one of amlx5m-boot. The feed of the image is the X5M one. Copyright 2026 FARES3NZI.
PR:x5m = "r8"
FEEDS:x5m = ""
do_install:x5m() {
	install -d ${D}${sysconfdir}/opkg
}
ALLOW_EMPTY:${PN}:x5m = "1"
