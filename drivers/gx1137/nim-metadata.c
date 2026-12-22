/* X5M project modifications: Copyright (c) 2026 FARES3NZI.
 * Upstream notices and licenses remain applicable. See NOTICE-FARES3NZI.txt. */
// Publish Enigma's legacy metadata only after userspace verifies the real DVB FE.
#include <linux/module.h>
#include <linux/proc_fs.h>
#include <linux/seq_file.h>
static char *frontend_name;
module_param(frontend_name,charp,0444);
static struct proc_dir_entry *entry;
static int nim_show(struct seq_file *s,void *unused)
{
 seq_printf(s,"NIM Socket 0:\n\tType: DVB-S2\n\tName: %s\n\tFrontend_Device: 0\n\tI2C_Device: 0\n\tHas_Outputs: no\n\tSupports_Blind_Scan: no\n",frontend_name);
 return 0;
}
static int __init nim_init(void)
{
 if(!frontend_name || !*frontend_name)return -EINVAL;
 entry=proc_create_single_data("bus/nim_sockets",0444,NULL,nim_show,NULL);
 return entry?0:-ENOMEM;
}
static void __exit nim_exit(void) { proc_remove(entry); }
module_init(nim_init);module_exit(nim_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Enigma NIM metadata for a separately verified real X5M DVB frontend");
