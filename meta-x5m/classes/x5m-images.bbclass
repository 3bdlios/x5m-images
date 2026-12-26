# SPDX-License-Identifier: GPL-3.0-only
# X5M image: USB stick / SD card with the amlx5m boot system. Copyright 2026 FARES3NZI.
# The root filesystem (tar.bz2) is assembled into the disk image by the X5M assembler
# (x5m-packages/mkimage-src.py) with the amlx5m boot system, outside bitbake.
IMAGE_FSTYPES += "tar.bz2"

# The X5M image carries the names X5M and amlx5m only. The build warns when a file name or a
# file of the root filesystem still holds the name of another boot system or machine; the
# list is in ${WORKDIR}/x5m-foreign-names.txt.
X5M_FOREIGN_NAMES = "amlx[0-9]sd"
ROOTFS_POSTPROCESS_COMMAND:append = " x5m_check_names"
x5m_check_names () {
	hits=${WORKDIR}/x5m-foreign-names.txt
	( cd ${IMAGE_ROOTFS} && { find . | grep -iE '${X5M_FOREIGN_NAMES}' || true; grep -rlaiE '${X5M_FOREIGN_NAMES}' . 2>/dev/null || true; } ) | sort -u > $hits
	if [ -s $hits ]; then
		bbwarn "X5M: $(wc -l < $hits) files still carry another boot system's name (${X5M_FOREIGN_NAMES}), see $hits"
	fi
}

# The samba-common package writes its PAM line with "echo -e"; the shell of the build host
# keeps the "-e" and no password can be changed on the box.
ROOTFS_POSTPROCESS_COMMAND:append = " x5m_fix_pam"
x5m_fix_pam () {
	if [ -f ${IMAGE_ROOTFS}${sysconfdir}/pam.d/common-password ]; then
		sed -i 's/^-e password/password/' ${IMAGE_ROOTFS}${sysconfdir}/pam.d/common-password
	fi
}
