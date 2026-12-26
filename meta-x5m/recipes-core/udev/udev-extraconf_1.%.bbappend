PR:append:x5m = ".1"
# mount.sh reads each line of mount.ignorelist as a regular expression: "/dev/mmcblk0*"
# (MTD_BLACK plus "*") also matches /dev/mmcblk1, the SD card. "/dev/mmcblk0" matches the
# eMMC with all its partitions only.
do_install[postfuncs] += "x5m_ignore_emmc_only x5m_automount_label"
x5m_ignore_emmc_only() {
    sed -i 's#^/dev/mmcblk.*#/dev/mmcblk0#' ${D}${sysconfdir}/udev/mount.ignorelist
    grep -qx '/dev/mmcblk0' ${D}${sysconfdir}/udev/mount.ignorelist || bbfatal "mount.ignorelist: no eMMC entry"
}
# The label in automount.rules carries the name of this machine.
x5m_automount_label() {
    sed -i -E 's/[a-z0-9]+_automount_end/x5m_automount_end/' ${D}${sysconfdir}/udev/rules.d/automount.rules
    [ "$(grep -c 'x5m_automount_end' ${D}${sysconfdir}/udev/rules.d/automount.rules)" = 2 ] || bbfatal "automount.rules: label not found"
}
