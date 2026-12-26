// SPDX-License-Identifier: GPL-2.0-only
/*
 * x5m_ir_wakeup: the infrared power keys that switch an S905X5M box on again.
 * Copyright 2026 FARES3NZI.
 *
 * In power off only the standby processor runs. On this chip it knows no key by
 * itself: it wakes the box with the list of the "set IR state" mailbox command. The
 * vendor's IR driver sends that list, the mainline one used here does not.
 *
 * keys: IR frames as the decoder hardware shows them, for NEC
 * ~command << 24 | command << 16 | second address byte << 8 | first address byte.
 * They go out before the power keys of the box's device tree (ir_wakeup_key). Writing
 * the parameter sends the list again; the processor keeps it until the power is cut.
 */
#include <linux/device.h>
#include <linux/input-event-codes.h>
#include <linux/kernel.h>
#include <linux/mailbox_client.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/slab.h>
#include <linux/amlogic/aml_mbox.h>
#include <linux/amlogic/aml_mbox_cmd.h>

#define SET_WAKEUP_LIST	0
#define MAX_KEYS	16
#define HEADER		3	/* command, number of keys, wake reason bits */

static DEFINE_MUTEX(lock);
static struct device *root;
static struct mbox_chan *chan;
static u32 user_key[MAX_KEYS];
static int user_keys;

static void add_key(u32 *data, u32 key)
{
	int i;

	if (!key || data[1] >= MAX_KEYS)
		return;
	for (i = 0; i < data[1]; i++)
		if (data[HEADER + i] == key)
			return;
	data[HEADER + data[1]++] = key;
}

static int send_list(void)
{
	struct device_node *np = of_find_node_by_path("/ir_wakeup_key");
	u32 data[MAX_KEYS + HEADER] = { SET_WAKEUP_LIST };
	u32 entry[3];	/* frame, wake reason (0 = power key), reported key */
	int i, j, ret;

	for (i = 0; i < user_keys; i++)
		add_key(data, user_key[i]);
	for (i = 0; np; i++) {
		for (j = 0; j < 3; j++)
			if (of_property_read_u32_index(np, "wakeup_key", i * 3 + j, &entry[j]))
				break;
		if (j < 3)
			break;
		if (!entry[1] && entry[2] == KEY_POWER)
			add_key(data, entry[0]);
	}
	of_node_put(np);
	i = data[1];
	ret = aml_mbox_transfer_data(chan, MBOX_CMD_SET_IR_STATE, data, sizeof(data),
				     data, sizeof(data), MBOX_SYNC);
	if (ret < 0)
		dev_err(root, "the standby processor did not take the power keys: %d\n", ret);
	else
		dev_info(root, "%d power keys sent (%d of the user's remote)\n", i, user_keys);
	return ret < 0 ? ret : 0;
}

static int keys_set(const char *val, const struct kernel_param *kp)
{
	unsigned int key[MAX_KEYS];
	char *copy, *next, *word;
	int n = 0, ret = 0;

	copy = kstrdup(val, GFP_KERNEL);
	if (!copy)
		return -ENOMEM;
	next = strim(copy);
	while ((word = strsep(&next, ", ")) != NULL) {
		if (!*word)
			continue;
		if (n == MAX_KEYS) {
			ret = -E2BIG;
			break;
		}
		ret = kstrtouint(word, 0, &key[n]);
		if (ret)
			break;
		n++;
	}
	kfree(copy);
	if (ret)
		return ret;
	mutex_lock(&lock);
	memcpy(user_key, key, n * sizeof(*key));
	user_keys = n;
	if (chan)
		ret = send_list();
	mutex_unlock(&lock);
	return ret;
}

static int keys_get(char *buffer, const struct kernel_param *kp)
{
	int i, len = 0;

	mutex_lock(&lock);
	for (i = 0; i < user_keys; i++)
		len += scnprintf(buffer + len, PAGE_SIZE - len, "%s0x%08x", i ? "," : "", user_key[i]);
	len += scnprintf(buffer + len, PAGE_SIZE - len, "\n");
	mutex_unlock(&lock);
	return len;
}

static const struct kernel_param_ops keys_ops = { .set = keys_set, .get = keys_get };
module_param_cb(keys, &keys_ops, NULL, 0644);
MODULE_PARM_DESC(keys, "IR frames of the user's power keys, comma separated");

static int __init x5m_ir_wakeup_init(void)
{
	struct device_node *np;
	int ret;

	/* the receiver's node names the mailbox of the vendor's IR driver */
	for_each_node_with_property(np, "wakeup_map")
		if (of_find_property(np, "mboxes", NULL))
			break;
	if (!np)
		return -ENODEV;
	root = root_device_register("x5m-ir-wakeup");
	if (IS_ERR(root)) {
		of_node_put(np);
		return PTR_ERR(root);
	}
	root->of_node = np;
	mutex_lock(&lock);
	chan = aml_mbox_request_channel_byidx(root, 0);
	if (IS_ERR_OR_NULL(chan)) {
		ret = chan ? PTR_ERR(chan) : -ENODEV;
		chan = NULL;
	} else {
		ret = send_list();
		if (ret) {
			mbox_free_channel(chan);
			chan = NULL;
		}
	}
	mutex_unlock(&lock);
	if (ret) {
		root->of_node = NULL;
		root_device_unregister(root);
		of_node_put(np);
	}
	return ret;
}

static void __exit x5m_ir_wakeup_exit(void)
{
	struct device_node *np = root->of_node;

	mutex_lock(&lock);
	mbox_free_channel(chan);
	chan = NULL;
	mutex_unlock(&lock);
	root->of_node = NULL;
	root_device_unregister(root);
	of_node_put(np);
}

module_init(x5m_ir_wakeup_init);
module_exit(x5m_ir_wakeup_exit);

MODULE_DESCRIPTION("IR power keys for the standby processor of S905X5M boxes");
MODULE_AUTHOR("FARES3NZI");
MODULE_LICENSE("GPL");
