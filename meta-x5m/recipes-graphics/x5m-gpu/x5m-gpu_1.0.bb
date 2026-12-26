# SPDX-License-Identifier: GPL-2.0-only
# Copyright 2026 FARES3NZI (recipe, start script).
SUMMARY = "Mali-G310 of the S905X5M: OpenGL ES on the framebuffer"
DESCRIPTION = "Arm's library for this GPU exists for GBM and Wayland only; fbdev-egl.c of \
OE-Alliance is a layer over it with the framebuffer interface. x5m-gpu loads the kernel driver \
with the GPU firmware the amlx5m boot system copied from the box's Android."
# The Arm library is closed; fbdev-egl.c is GPL-2.0-only.
require conf/license/license-close.inc
COMPATIBLE_MACHINE = "^x5m$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

GPU_REV = "2e7fc9325857953a3ced495b752d42e055bc9ddc"
SRC_URI = "file://fbdev-egl.c file://x5m-gpu \
    https://raw.githubusercontent.com/CoreELEC/opengl-meson/${GPU_REV}/lib/arm64/valhall/r44p0/wayland/libMali_g310_dmaheap.so;name=mali;downloadfilename=libMali-g310-r44p0-wayland-drm.so"
SRC_URI[mali.sha256sum] = "bbcc35ca4cf902a80535a31f7c36e6dd417dd7452a43f7b5e4600fc4ace0f906"
S = "${UNPACKDIR}"

DEPENDS = "gtx-mali-fbdev libdrm wayland patchelf-native"
do_configure[noexec] = "1"

do_compile() {
	cp ${S}/libMali-g310-r44p0-wayland-drm.so ${B}/libMali-g310.so
	# Both files would be libMali.so to the loader.
	patchelf --set-soname libMali-g310.so ${B}/libMali-g310.so
	${CC} ${CFLAGS} ${LDFLAGS} -Wall -Wextra -fPIC -fvisibility=hidden -shared -Wl,-soname,libMali.so \
		-Wl,--no-as-needed -Wl,--allow-shlib-undefined -Wl,-rpath,${libdir}/mali/valhall \
		-o ${B}/libMali.so ${S}/fbdev-egl.c -L${B} -l:libMali-g310.so -ldl -lpthread
}

do_install() {
	install -Dm0755 ${B}/libMali.so ${D}${libdir}/mali/valhall/libMali.so
	install -Dm0755 ${B}/libMali-g310.so ${D}${libdir}/mali/valhall/libMali-g310.so
	install -Dm0755 ${S}/x5m-gpu ${D}${sysconfdir}/init.d/x5m-gpu
	install -d ${D}${sysconfdir}/rcS.d ${D}${nonarch_base_libdir}/firmware
	ln -s ../init.d/x5m-gpu ${D}${sysconfdir}/rcS.d/S07x5m-gpu
	ln -s /run/x5m/mali_csffw.bin ${D}${nonarch_base_libdir}/firmware/mali_csffw.bin
}

FILES:${PN} = "${libdir}/mali ${sysconfdir} ${nonarch_base_libdir}/firmware"
PRIVATE_LIBS = "libMali.so libMali-g310.so"
RDEPENDS:${PN} = "wayland libdrm libstdc++ gtx-mali-fbdev x5m-mali util-linux-blkid"
INSANE_SKIP:${PN} += "already-stripped ldflags useless-rpaths file-rdeps dev-so"
