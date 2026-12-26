# SPDX-License-Identifier: GPL-2.0-only
# X5M kernel drivers: the folders in one module build (OE recipe x5m-kmods,
# or kmake.sh M=$PWD modules).
ifneq ($(KERNELRELEASE),)
obj-m += display/ gx1137/ irwakeup/ seckey/
else
KERNEL_SRC ?= /lib/modules/$(shell uname -r)/build
all:
	$(MAKE) -C $(KERNEL_SRC) M=$(CURDIR) modules
modules_install:
	$(MAKE) -C $(KERNEL_SRC) M=$(CURDIR) modules_install
clean:
	$(MAKE) -C $(KERNEL_SRC) M=$(CURDIR) clean
endif
