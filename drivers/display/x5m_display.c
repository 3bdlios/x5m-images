// SPDX-License-Identifier: GPL-2.0-only
/*
 * x5m_display: front display of S905X5M boxes for Enigma2.
 * Copyright 2026 FARES3NZI (X5M).
 *
 * Controllers on bit-banged lines:
 *   FD650    two wires (clock, data), I2C-like, MSB first, a digit per command; 4 digits
 *   HT1628   three wires (clock, data, strobe), LSB first, the RAM in one frame; 4 digits
 *            with symbols beside them (X88 Pro X5M)
 *   AiP1944  as the HT1628, 32 bytes of RAM: eight 14-segment positions of four bytes
 *            each (GAZAL and other boxes with a green VFD). Byte 0: segments a..f in
 *            bits 0..5, the left half of the middle bar in bit 6, the dot in bit 7;
 *            byte 1 bit 2: the right half of the middle bar.
 *
 * Enigma2 ("7segment" display) uses:
 *   /dev/dbox/lcd0                   text: the time "12:34", a channel number, a word
 *   /proc/stb/lcd/vfd                0 off, 1 on
 *   /proc/stb/lcd/oled_brightness    0..255, 0 off
 *
 * The lines come from the device tree ("x5m,fd650" / "x5m,ht1628" / "x5m,aip1944" and
 * the names of the openATV kernel's boards, GPIOs clk, dio, stb), or from the module
 * parameters chip, clk, dio, stb (pin names such as GPIODV_3): the amlx5m boot system
 * reads them from the box's own Android (/vendor/etc/fpanel/cfg_fp.ini). Given by
 * parameter, the lines are driven through the S905X5M (S7D) GPIO registers: the
 * vendor device tree hands these pins to audio functions the boxes do not wire. Their
 * previous function is put back when the module goes.
 */
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/if_arp.h>
#include <linux/io.h>
#include <linux/kref.h>
#include <linux/map_to_7segment.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/netdevice.h>
#include <linux/of.h>
#include <linux/of_device.h>
#include <linux/platform_device.h>
#include <linux/proc_fs.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/workqueue.h>

#define X5M_MAXPOS	8
#define X5M_DOT		0x80		/* dot of a position, in its segment byte */
#define X5M_MID		0x40		/* middle bar (g) of the seven segment code */
#define X5M_LEVELS	8		/* all controllers dim in eight steps */

static SEG7_DEFAULT_MAP(x5m_seg7);

static char *chip;
static char *clk;
static char *dio;
static char *stb;
static bool make_stb;
module_param(make_stb, bool, 0444);
MODULE_PARM_DESC(make_stb, "create /proc/stb (boxes without an stb platform driver)");
module_param(chip, charp, 0444);
MODULE_PARM_DESC(chip, "fd650, ht1628 or aip1944: drive the display without a device tree node");
module_param(clk, charp, 0444);
MODULE_PARM_DESC(clk, "clock line, a pin name such as GPIODV_3");
module_param(dio, charp, 0444);
MODULE_PARM_DESC(dio, "data line");
module_param(stb, charp, 0444);
MODULE_PARM_DESC(stb, "strobe line (HT1628, AiP1944)");

struct x5m_panel;

struct x5m_chip {
	const char *name;
	bool strobe;					/* needs the stb line */
	unsigned int positions;
	void (*show)(struct x5m_panel *p, unsigned int level);	/* level 1..8 */
	void (*blank)(struct x5m_panel *p);
};

enum { X5M_SYM_COLON, X5M_SYM_POWER, X5M_SYM_LAN, X5M_SYM_WIFI, X5M_SYMS };
enum { X5M_CLK, X5M_DIO, X5M_STB, X5M_LINES };

/* A line: a GPIO descriptor, or a pin of the S7D GPIO registers. */
struct x5m_line {
	struct gpio_desc *desc;
	void __iomem *mux, *dir, *out;
	unsigned int bit, muxshift;
	u32 oldmux;
	bool raw;
};

struct x5m_panel {
	struct kref ref;
	struct mutex lock;			/* panel state and the bus */
	const struct x5m_chip *chip;
	struct x5m_line line[X5M_LINES];
	void __iomem *regs;			/* S7D pin registers (raw lines) */
	u32 sym[X5M_SYMS];
	u8 seg[X5M_MAXPOS];			/* seven segment codes with the dot */
	unsigned int brightness;		/* 0..255 */
	bool on, alive, lan, wifi;
	bool owned;				/* the X5M plugin writes: Enigma2's own text waits */
	struct miscdevice misc, own;
	struct proc_dir_entry *proc;
	struct notifier_block netnb;
	struct work_struct network;
};

/* ------------------------------------------------------------------ S7D pins */

#define S7D_PINS	0xfe004000	/* pin function registers; GPIO registers at +0xc0 */
#define S7D_GPIO	0xc0

static const struct s7d_bank {
	const char *name;
	unsigned int count, mux, muxshift, dir, out;	/* register numbers (32 bit words) */
} s7d_banks[] = {
	{ "GPIOE_",   2, 0x012, 0, 0x042, 0x041 },
	{ "GPIOB_",  14, 0x000, 0, 0x062, 0x061 },
	{ "GPIOC_",   8, 0x009, 0, 0x052, 0x051 },
	{ "GPIOD_",   5, 0x010, 0, 0x032, 0x031 },
	{ "GPIODV_",  7, 0x002, 0, 0x072, 0x071 },
	{ "GPIOH_",  12, 0x00b, 0, 0x022, 0x021 },
	{ "GPIOX_",  20, 0x003, 0, 0x012, 0x011 },
	{ "GPIOZ_",  13, 0x006, 0, 0x002, 0x001 },
};

static int s7d_line(struct x5m_panel *p, struct x5m_line *l, const char *name)
{
	unsigned int i, n, shift;

	for (i = 0; i < ARRAY_SIZE(s7d_banks); i++) {
		const struct s7d_bank *b = &s7d_banks[i];
		size_t len = strlen(b->name);

		if (strncasecmp(name, b->name, len) || kstrtouint(name + len, 10, &n) || n >= b->count)
			continue;
		shift = b->muxshift + 4 * n;	/* four bits of function per pin */
		l->mux = p->regs + 4 * (b->mux + shift / 32);
		l->muxshift = shift % 32;
		l->dir = p->regs + S7D_GPIO + 4 * b->dir;
		l->out = p->regs + S7D_GPIO + 4 * b->out;
		l->bit = n;
		l->raw = true;
		return 0;
	}
	return -EINVAL;
}

static void s7d_claim(struct x5m_line *l)
{
	l->oldmux = (readl(l->mux) >> l->muxshift) & 0xf;
	writel(readl(l->out) | BIT(l->bit), l->out);		/* idle high */
	writel(readl(l->dir) & ~BIT(l->bit), l->dir);		/* output */
	writel(readl(l->mux) & ~(0xf << l->muxshift), l->mux);	/* function 0: GPIO */
}

static void s7d_release(struct x5m_line *l)
{
	writel((readl(l->mux) & ~(0xf << l->muxshift)) | (l->oldmux << l->muxshift), l->mux);
}

/* ------------------------------------------------------------------ wires */

static void x5m_wire(struct x5m_panel *p, int which, int v)
{
	struct x5m_line *l = &p->line[which];

	if (!l->raw)
		gpiod_set_value_cansleep(l->desc, v);
	else if (v)
		writel(readl(l->out) | BIT(l->bit), l->out);
	else
		writel(readl(l->out) & ~BIT(l->bit), l->out);
}

static inline void x5m_tick(void)
{
	udelay(4);	/* the controllers take far faster clocks; this is margin */
}

/* FD650: start and stop as on I2C, eight data bits and an acknowledge clock. */
static void fd650_frame(struct x5m_panel *p, u8 cmd, u8 data)
{
	u8 bytes[2] = { cmd, data };
	int b, bit;

	x5m_wire(p, X5M_DIO, 1);
	x5m_wire(p, X5M_CLK, 1);
	x5m_tick();
	x5m_wire(p, X5M_DIO, 0);	/* start: data falls while the clock is high */
	x5m_tick();
	for (b = 0; b < 2; b++) {
		for (bit = 7; bit >= 0; bit--) {
			x5m_wire(p, X5M_CLK, 0);
			x5m_wire(p, X5M_DIO, (bytes[b] >> bit) & 1);
			x5m_tick();
			x5m_wire(p, X5M_CLK, 1);
			x5m_tick();
		}
		x5m_wire(p, X5M_CLK, 0);	/* acknowledge slot: data released */
		x5m_wire(p, X5M_DIO, 1);
		x5m_tick();
		x5m_wire(p, X5M_CLK, 1);
		x5m_tick();
	}
	x5m_wire(p, X5M_CLK, 0);
	x5m_wire(p, X5M_DIO, 0);
	x5m_tick();
	x5m_wire(p, X5M_CLK, 1);
	x5m_tick();
	x5m_wire(p, X5M_DIO, 1);	/* stop: data rises while the clock is high */
	x5m_tick();
}

#define FD650_SYSTEM	0x48		/* data: intensity << 4 | 1 (on), intensity 0 = 8 */
#define FD650_DIGIT	0x68		/* + 2 * digit */

static void fd650_show(struct x5m_panel *p, unsigned int level)
{
	int i;

	fd650_frame(p, FD650_SYSTEM, ((level % X5M_LEVELS) << 4) | 0x01);
	for (i = 0; i < 4; i++)
		fd650_frame(p, FD650_DIGIT + 2 * i, p->seg[i]);
}

static void fd650_blank(struct x5m_panel *p)
{
	fd650_frame(p, FD650_SYSTEM, 0x00);
}

/* HT1628 and AiP1944: bytes LSB first, taken at the rising clock, in one strobe frame. */
static void ht_frame(struct x5m_panel *p, const u8 *bytes, int count)
{
	int bit;

	x5m_wire(p, X5M_STB, 0);
	x5m_tick();
	for (; count > 0; count--, bytes++) {
		for (bit = 0; bit < 8; bit++) {
			x5m_wire(p, X5M_CLK, 0);
			x5m_wire(p, X5M_DIO, (*bytes >> bit) & 1);
			x5m_tick();
			x5m_wire(p, X5M_CLK, 1);
			x5m_tick();
		}
	}
	x5m_wire(p, X5M_STB, 1);
	x5m_tick();
}

static void ht_cmd(struct x5m_panel *p, u8 cmd)
{
	ht_frame(p, &cmd, 1);
}

#define HT_MODE		0x03		/* display mode */
#define HT_DATA		0x40		/* write, auto-incremented address */
#define HT_ADDR		0xc0		/* first RAM address */
#define HT_CTRL		0x80		/* | 0x08 on | pulse width 0..7 */

static void ht_send(struct x5m_panel *p, const u8 *ram, int count, unsigned int level)
{
	u8 frame[1 + 32] = { HT_ADDR };

	memcpy(frame + 1, ram, count);
	ht_cmd(p, HT_MODE);
	ht_cmd(p, HT_DATA);
	ht_frame(p, frame, 1 + count);
	ht_cmd(p, HT_CTRL | 0x08 | (level - 1));
}

static void ht_blank(struct x5m_panel *p)
{
	ht_cmd(p, HT_CTRL);
}

/* HT1628: digit n at 2n, the symbols at 8 (bits named by the device tree). */
static void ht1628_show(struct x5m_panel *p, unsigned int level)
{
	u8 ram[14] = { 0 };
	u8 sym = p->sym[X5M_SYM_POWER];
	int i;

	for (i = 0; i < 4; i++)
		ram[2 * i] = p->seg[i] & ~X5M_DOT;
	if (p->seg[1] & X5M_DOT)
		sym |= p->sym[X5M_SYM_COLON];
	if (p->lan)
		sym |= p->sym[X5M_SYM_LAN];
	if (p->wifi)
		sym |= p->sym[X5M_SYM_WIFI];
	ram[8] = sym;
	ht_send(p, ram, sizeof(ram), level);
}

/* AiP1944: position n at 4n; the middle bar is two halves. */
#define AIP_MID_RIGHT	0x04		/* in the second byte of a position */

static void aip1944_show(struct x5m_panel *p, unsigned int level)
{
	u8 ram[32] = { 0 };
	int i;

	for (i = 0; i < X5M_MAXPOS; i++) {
		ram[4 * i] = p->seg[i];
		if (p->seg[i] & X5M_MID)
			ram[4 * i + 1] = AIP_MID_RIGHT;
	}
	ht_send(p, ram, sizeof(ram), level);
}

static const struct x5m_chip x5m_fd650 = {
	.name = "FD650", .positions = 4, .show = fd650_show, .blank = fd650_blank,
};
static const struct x5m_chip x5m_ht1628 = {
	.name = "HT1628", .strobe = true, .positions = 4, .show = ht1628_show, .blank = ht_blank,
};
static const struct x5m_chip x5m_aip1944 = {
	.name = "AiP1944", .strobe = true, .positions = 8, .show = aip1944_show, .blank = ht_blank,
};

/* ------------------------------------------------------------------ panel */

/* With the lock held. */
static void x5m_refresh(struct x5m_panel *p)
{
	if (!p->alive)
		return;
	if (!p->on || !p->brightness)
		p->chip->blank(p);
	else	/* 1..255 to the eight steps 1..8 */
		p->chip->show(p, 1 + (p->brightness - 1) * X5M_LEVELS / 255);
}

/*
 * Text of Enigma2 to segment codes: "12:34", "1234", "E2.0", "BBC 1" ...
 * ':' after the second character and '.' light the dot of the character before them.
 * On a display with more positions than characters the text is centred.
 */
static void x5m_parse(const char *text, size_t len, u8 *seg, unsigned int positions)
{
	u8 out[X5M_MAXPOS];
	unsigned int n = 0, shift;
	size_t i;

	memset(out, 0, sizeof(out));
	for (i = 0; i < len && text[i] && text[i] != '\n' && text[i] != '\r'; i++) {
		char c = text[i];

		if (c == ':' || c == '.') {
			if (n > 0)
				out[n - 1] |= X5M_DOT;
			continue;
		}
		if (n == positions)
			break;
		out[n++] = max(map_to_seg7(&x5m_seg7, c), 0);
	}
	shift = (positions - n) / 2;
	memset(seg, 0, X5M_MAXPOS);
	memcpy(seg + shift, out, n);
}

static void x5m_release(struct kref *ref)
{
	kfree(container_of(ref, struct x5m_panel, ref));
}

/* ------------------------------------------------------------------ /dev/dbox/lcd0 */

static const struct file_operations x5m_own_fops;

static int x5m_lcd_open(struct inode *inode, struct file *file)
{
	struct miscdevice *m = file->private_data;
	struct x5m_panel *p = m->fops == &x5m_own_fops ? container_of(m, struct x5m_panel, own)
						       : container_of(m, struct x5m_panel, misc);

	kref_get(&p->ref);	/* misc_open holds misc_mtx: no race with deregister */
	file->private_data = p;
	return nonseekable_open(inode, file);
}

static int x5m_lcd_close(struct inode *inode, struct file *file)
{
	kref_put(&((struct x5m_panel *)file->private_data)->ref, x5m_release);
	return 0;
}

static ssize_t x5m_text_write(struct file *file, const char __user *buf, size_t count, bool own)
{
	struct x5m_panel *p = file->private_data;
	char text[32];
	size_t len = min(count, sizeof(text));
	u8 seg[X5M_MAXPOS];
	ssize_t ret = count;

	if (copy_from_user(text, buf, len))
		return -EFAULT;
	x5m_parse(text, len, seg, p->chip->positions);
	mutex_lock(&p->lock);
	if (own)
		p->owned = true;
	if (p->alive && (own || !p->owned)) {
		memcpy(p->seg, seg, sizeof(seg));
		x5m_refresh(p);
	} else if (!p->alive) {
		ret = -ENODEV;
	}
	mutex_unlock(&p->lock);
	return ret;
}

static ssize_t x5m_lcd_write(struct file *file, const char __user *buf, size_t count, loff_t *pos)
{
	return x5m_text_write(file, buf, count, false);
}

/* /dev/x5m-display: the X5M Front Display plugin; from its first write on, the text of
 * /dev/dbox/lcd0 (Enigma2's own clock) is not shown. */
static ssize_t x5m_own_write(struct file *file, const char __user *buf, size_t count, loff_t *pos)
{
	return x5m_text_write(file, buf, count, true);
}

static const struct file_operations x5m_lcd_fops = {
	.owner = THIS_MODULE,
	.open = x5m_lcd_open,
	.release = x5m_lcd_close,
	.write = x5m_lcd_write,
	.llseek = no_llseek,
};

static const struct file_operations x5m_own_fops = {
	.owner = THIS_MODULE,
	.open = x5m_lcd_open,
	.release = x5m_lcd_close,
	.write = x5m_own_write,
	.llseek = no_llseek,
};

/* ------------------------------------------------------------------ /proc/stb/lcd */

static struct x5m_panel *x5m_single;	/* one display per box */
static struct proc_dir_entry *x5m_stb;	/* /proc/stb when this driver made it */
static struct platform_device *x5m_pdev;	/* made for the module parameters */

static ssize_t x5m_setting_read(struct file *file, char __user *buf, size_t count, loff_t *pos,
				bool brightness)
{
	struct x5m_panel *p = PDE_DATA(file_inode(file));
	char text[8];
	int len;

	mutex_lock(&p->lock);
	len = snprintf(text, sizeof(text), "%u\n", brightness ? p->brightness : p->on);
	mutex_unlock(&p->lock);
	return simple_read_from_buffer(buf, count, pos, text, len);
}

static ssize_t x5m_setting_write(struct file *file, const char __user *buf, size_t count,
				 bool brightness)
{
	struct x5m_panel *p = PDE_DATA(file_inode(file));
	unsigned int v;
	int err = kstrtouint_from_user(buf, count, 0, &v);

	if (err)
		return err;
	if (v > (brightness ? 255 : 1))
		return -ERANGE;
	mutex_lock(&p->lock);
	if (brightness)
		p->brightness = v;
	else
		p->on = v;
	x5m_refresh(p);
	mutex_unlock(&p->lock);
	return count;
}

static ssize_t x5m_vfd_read(struct file *f, char __user *b, size_t c, loff_t *o)
{
	return x5m_setting_read(f, b, c, o, false);
}

static ssize_t x5m_vfd_write(struct file *f, const char __user *b, size_t c, loff_t *o)
{
	return x5m_setting_write(f, b, c, false);
}

static ssize_t x5m_bright_read(struct file *f, char __user *b, size_t c, loff_t *o)
{
	return x5m_setting_read(f, b, c, o, true);
}

static ssize_t x5m_bright_write(struct file *f, const char __user *b, size_t c, loff_t *o)
{
	return x5m_setting_write(f, b, c, true);
}

static const struct proc_ops x5m_vfd_ops = {
	.proc_read = x5m_vfd_read, .proc_write = x5m_vfd_write, .proc_lseek = default_llseek,
};
static const struct proc_ops x5m_bright_ops = {
	.proc_read = x5m_bright_read, .proc_write = x5m_bright_write, .proc_lseek = default_llseek,
};

/* ------------------------------------------------------------------ network symbols */

static void x5m_net_check(struct work_struct *work)
{
	struct x5m_panel *p = container_of(work, struct x5m_panel, network);
	struct net_device *nd;
	bool lan = false, wifi = false;

	rcu_read_lock();
	for_each_netdev_rcu(&init_net, nd) {
		if (!nd->dev.parent || !netif_running(nd) || !netif_carrier_ok(nd))
			continue;	/* virtual devices have no parent */
		if (nd->ieee80211_ptr)
			wifi = true;
		else if (nd->type == ARPHRD_ETHER)
			lan = true;
	}
	rcu_read_unlock();

	mutex_lock(&p->lock);
	if (lan != p->lan || wifi != p->wifi) {
		p->lan = lan;
		p->wifi = wifi;
		x5m_refresh(p);
	}
	mutex_unlock(&p->lock);
}

static int x5m_net_event(struct notifier_block *nb, unsigned long event, void *ptr)
{
	if (event == NETDEV_UP || event == NETDEV_DOWN || event == NETDEV_CHANGE ||
	    event == NETDEV_UNREGISTER)
		schedule_work(&container_of(nb, struct x5m_panel, netnb)->network);
	return NOTIFY_DONE;
}

/* ------------------------------------------------------------------ driver */

static const struct x5m_chip *x5m_chip_named(const char *name)
{
	if (!name)
		return NULL;
	if (sysfs_streq(name, "fd650"))
		return &x5m_fd650;
	if (sysfs_streq(name, "ht1628"))
		return &x5m_ht1628;
	if (sysfs_streq(name, "aip1944"))
		return &x5m_aip1944;
	return NULL;
}

/* The lines: from the device tree, or the S7D pins named by the module parameters. */
static int x5m_lines(struct x5m_panel *p, struct device *dev)
{
	static const char *const ids[X5M_LINES] = { "clk", "dio", "stb" };
	const char *names[X5M_LINES] = { clk, dio, stb };
	int i, err;

	if (dev->of_node) {
		for (i = 0; i < X5M_LINES; i++) {
			if (i == X5M_STB && !p->chip->strobe)
				break;
			p->line[i].desc = devm_gpiod_get(dev, ids[i], GPIOD_OUT_HIGH);
			if (IS_ERR(p->line[i].desc))
				return dev_err_probe(dev, PTR_ERR(p->line[i].desc), "no %s GPIO\n", ids[i]);
		}
		return 0;
	}
	p->regs = devm_ioremap(dev, S7D_PINS, 0x400);
	if (!p->regs)
		return -ENOMEM;
	for (i = 0; i < X5M_LINES; i++) {
		if (i == X5M_STB && !p->chip->strobe)
			break;
		if (!names[i] || s7d_line(p, &p->line[i], names[i])) {
			dev_err(dev, "%s: no S905X5M pin \"%s\"\n", ids[i], names[i] ?: "");
			return -EINVAL;
		}
	}
	for (i = 0; i < X5M_LINES; i++)
		if (p->line[i].raw)
			s7d_claim(&p->line[i]);
	err = 0;
	return err;
}

static void x5m_unclaim(struct x5m_panel *p)
{
	int i;

	for (i = 0; i < X5M_LINES; i++)
		if (p->line[i].raw)
			s7d_release(&p->line[i]);
}

static int x5m_probe(struct platform_device *pdev)
{
	static const char *const sym_props[X5M_SYMS] = {
		"colon-bits", "power-bits", "lan-bits", "wifi-bits"
	};
	struct device *dev = &pdev->dev;
	struct x5m_panel *p;
	int i, err;

	if (x5m_single)
		return -EBUSY;
	p = kzalloc(sizeof(*p), GFP_KERNEL);
	if (!p)
		return -ENOMEM;
	kref_init(&p->ref);
	mutex_init(&p->lock);
	p->chip = dev->of_node ? of_device_get_match_data(dev) : x5m_chip_named(chip);
	err = p->chip ? x5m_lines(p, dev) : -EINVAL;
	if (err) {
		kfree(p);
		return err;
	}
	if (dev->of_node)
		for (i = 0; i < X5M_SYMS; i++)
			of_property_read_u32(dev->of_node, sym_props[i], &p->sym[i]);

	p->on = true;
	p->brightness = 255;
	p->alive = true;
	for (i = 0; i < p->chip->positions; i++)
		p->seg[i] = X5M_MID;	/* dashes until Enigma2 writes */
	mutex_lock(&p->lock);
	x5m_refresh(p);
	mutex_unlock(&p->lock);

	err = -ENOMEM;
	if (!make_stb) {
		p->proc = proc_mkdir("stb/lcd", NULL);
	} else {	/* no /proc/stb on boxes without an stb platform driver */
		x5m_stb = proc_mkdir("stb", NULL);
		p->proc = x5m_stb ? proc_mkdir("lcd", x5m_stb) : NULL;
	}
	if (!p->proc ||
	    !proc_create_data("vfd", 0644, p->proc, &x5m_vfd_ops, p) ||
	    !proc_create_data("oled_brightness", 0644, p->proc, &x5m_bright_ops, p))
		goto fail;

	p->misc.minor = MISC_DYNAMIC_MINOR;
	p->misc.name = "x5m-lcd0";
	p->misc.nodename = "dbox/lcd0";
	p->misc.parent = dev;
	p->misc.fops = &x5m_lcd_fops;
	err = misc_register(&p->misc);
	if (err)
		goto fail;
	p->own.minor = MISC_DYNAMIC_MINOR;
	p->own.name = "x5m-display";
	p->own.parent = dev;
	p->own.fops = &x5m_own_fops;
	err = misc_register(&p->own);
	if (err) {
		misc_deregister(&p->misc);
		goto fail;
	}

	if (p->sym[X5M_SYM_LAN] || p->sym[X5M_SYM_WIFI]) {
		INIT_WORK(&p->network, x5m_net_check);
		p->netnb.notifier_call = x5m_net_event;
		if (register_netdevice_notifier(&p->netnb))	/* replays present devices */
			p->netnb.notifier_call = NULL;
	}
	platform_set_drvdata(pdev, p);
	x5m_single = p;
	dev_info(dev, "%s front display, %u positions%s\n", p->chip->name, p->chip->positions,
		 p->regs ? ", S905X5M pins" : "");
	return 0;

fail:
	proc_remove(p->proc);
	proc_remove(x5m_stb);
	x5m_stb = NULL;
	mutex_lock(&p->lock);
	p->chip->blank(p);
	p->alive = false;
	mutex_unlock(&p->lock);
	x5m_unclaim(p);
	kref_put(&p->ref, x5m_release);
	return err;
}

static void x5m_stop(struct x5m_panel *p)
{
	mutex_lock(&p->lock);
	if (p->alive)
		p->chip->blank(p);
	p->alive = false;	/* open files see -ENODEV from now on */
	mutex_unlock(&p->lock);
}

static int x5m_remove(struct platform_device *pdev)
{
	struct x5m_panel *p = platform_get_drvdata(pdev);

	if (p->netnb.notifier_call) {
		unregister_netdevice_notifier(&p->netnb);
		cancel_work_sync(&p->network);
	}
	misc_deregister(&p->own);
	misc_deregister(&p->misc);
	proc_remove(p->proc);
	proc_remove(x5m_stb);
	x5m_stb = NULL;
	x5m_stop(p);
	x5m_unclaim(p);
	x5m_single = NULL;
	kref_put(&p->ref, x5m_release);
	return 0;
}

static void x5m_shutdown(struct platform_device *pdev)
{
	struct x5m_panel *p = platform_get_drvdata(pdev);

	if (p)
		x5m_stop(p);	/* dark while the box is off */
}

static const struct of_device_id x5m_display_ids[] = {
	{ .compatible = "x5m,fd650", .data = &x5m_fd650 },
	{ .compatible = "x5m,ht1628", .data = &x5m_ht1628 },
	{ .compatible = "x5m,aip1944", .data = &x5m_aip1944 },
	{ .compatible = "oe-alliance,amlx3sd-fd650", .data = &x5m_fd650 },
	{ .compatible = "oe-alliance,amlx3sd-ht1628", .data = &x5m_ht1628 },
	{ }
};
MODULE_DEVICE_TABLE(of, x5m_display_ids);

static struct platform_driver x5m_display_driver = {
	.probe = x5m_probe,
	.remove = x5m_remove,
	.shutdown = x5m_shutdown,
	.driver = {
		.name = "x5m-display",
		.of_match_table = x5m_display_ids,
	},
};

static int __init x5m_display_init(void)
{
	int err = platform_driver_register(&x5m_display_driver);

	if (err || !chip)
		return err;
	x5m_pdev = platform_device_register_simple("x5m-display", -1, NULL, 0);
	if (IS_ERR(x5m_pdev)) {
		platform_driver_unregister(&x5m_display_driver);
		return PTR_ERR(x5m_pdev);
	}
	return 0;
}

static void __exit x5m_display_exit(void)
{
	if (x5m_pdev)
		platform_device_unregister(x5m_pdev);
	platform_driver_unregister(&x5m_display_driver);
}

module_init(x5m_display_init);
module_exit(x5m_display_exit);

MODULE_DESCRIPTION("X5M front display (FD650, HT1628, AiP1944) for Enigma2");
MODULE_AUTHOR("FARES3NZI (X5M)");
MODULE_LICENSE("GPL");
