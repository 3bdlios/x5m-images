# SPDX-License-Identifier: GPL-3.0-only
# X5M start order. Copyright 2026 FARES3NZI.
# Enigma2 starts beside the network services, it does not wait for them.
do_install:append:x5m() {
	sed -i 's|^l3:3:wait:/etc/init.d/rc 3$|l3:3:once:/etc/init.d/rc 3|' ${D}${sysconfdir}/inittab
	grep -q '^l3:3:once:' ${D}${sysconfdir}/inittab || bbfatal "inittab: no l3 line"
}
