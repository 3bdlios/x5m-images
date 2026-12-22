// SPDX-License-Identifier: GPL-2.0
/* X5M project modifications: Copyright (c) 2026 FARES3NZI.
 * Upstream notices and licenses remain applicable. See NOTICE-FARES3NZI.txt. */
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/property.h>
#include <linux/of.h>
#include "main.h"
/* S7D register/capability values from the vendor meson-s7d.dtsi. */
static const u32 offsets[] = {0x80,0x88,0x8c,0x90,0x94,0x98,0x9c};
static const u32 caps[] = {0x2407,0x6bf,0,64,0,32};
static const struct property_entry props[] = {
 PROPERTY_ENTRY_U32_ARRAY("kt_offset",offsets),
 PROPERTY_ENTRY_U32_ARRAY("kt_cap",caps),
 PROPERTY_ENTRY_U32("kt_reserved",0),
 PROPERTY_ENTRY_U32("kt_host_key_max_len",32), {}
};
static const struct resource resources[] = {
 { .start=0xfe440500,.end=0xfe44059f,.flags=IORESOURCE_MEM }
};
static struct platform_device *test_device;
static int __init x5m_init(void) {
 int ret;
 if (!of_machine_is_compatible("amlogic, s7d") && !of_machine_is_compatible("amlogic,s7d")) return -ENODEV;
 ret=aml_seckey_kt_init(); if(ret) return ret;
 test_device=platform_device_register_full(&(struct platform_device_info){
 .name="aml_kt",.id=PLATFORM_DEVID_NONE,.res=resources,.num_res=ARRAY_SIZE(resources),.properties=props});
 if(IS_ERR(test_device)){ret=PTR_ERR(test_device);aml_seckey_kt_exit();return ret;}
 if (!test_device->dev.driver) { platform_device_unregister(test_device); aml_seckey_kt_exit(); return -ENODEV; }
 ret=aml_key_driver_init();
 if(ret){platform_device_unregister(test_device);aml_seckey_kt_exit();}
 return ret;
}
static void __exit x5m_exit(void) {
 aml_key_driver_exit();platform_device_unregister(test_device);aml_seckey_kt_exit();
}
module_init(x5m_init); module_exit(x5m_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("X5M key table for the SC2 descrambler (/dev/key), from the Amlogic seckey driver");
MODULE_AUTHOR("FARES3NZI (X5M)");
