#!/bin/sh
# make for the openATV 5.15.196 kernel with openATV's GCC 16.2.0 (from the old OE build)
exec make -C /media/user/XCONN/kernel/linux-amlogic O=/media/user/XCONN/kernel/out-1221 ARCH=arm64 \
  CROSS_COMPILE=/home/user/Documents/ChatGPT/xcyber-openatv/build-gtx/builds/openvix/release/xcyber/tmp/sysroots-components/x86_64/binutils-cross-aarch64/usr/bin/aarch64-oe-linux/aarch64-oe-linux- \
  CC="/home/user/Documents/ChatGPT/xcyber-openatv/build-gtx/builds/openvix/release/xcyber/tmp/sysroots-components/x86_64/gcc-cross-aarch64/usr/bin/aarch64-oe-linux/aarch64-oe-linux-gcc -B/media/user/XCONN/kernel/toolbin/" \
  LD=/media/user/XCONN/kernel/toolbin/ld.bfd LOCALVERSION= KBUILD_BUILD_USER=openATV KBUILD_BUILD_HOST=www.opena.tv \
  KBUILD_BUILD_TIMESTAMP="Thu Dec 3 20:38:37 UTC 2026" dtstree=arch/arm64/boot/dts "$@"
