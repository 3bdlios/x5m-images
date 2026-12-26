# SPDX-License-Identifier: GPL-3.0-only
# X5M start time. Copyright 2026 FARES3NZI.
# ldconfig only when a library folder changed since the last cache.
do_install:append:x5m() {
	f=${D}${sysconfdir}/init.d/bootmisc.sh
	sed -i 's|^\([[:space:]]*\)/sbin/ldconfig$|\1if [ ! -s /etc/ld.so.cache ] \|\| [ -n "$(find /lib /usr/lib /etc/ld.so.conf -maxdepth 0 -newer /etc/ld.so.cache)" ]; then /sbin/ldconfig; fi|' $f
	grep -q 'newer /etc/ld.so.cache' $f || bbfatal "bootmisc.sh: no ldconfig line"
}
