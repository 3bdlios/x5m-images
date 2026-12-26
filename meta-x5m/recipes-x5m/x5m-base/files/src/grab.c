/* X5M (S905X5M): video screenshots for aio-grab, preloaded by /usr/bin/grab.
 * 1. grab recognises the Amlogic GE2D capture path (GTXCOMBO) only by /proc/stb/info/chipset
 *    (s905x3/d3/y3); here it says s905x5m, so for grab that one file reads "s905x3".
 * 2. amvideocap starts the GE2D copy without waiting for it (stretchblt_noalpha_noblk) and
 *    read() returns the buffer while GE2D still writes it: the last blocks (top right) hold
 *    an older picture. After the capturing read, wait for GE2D and copy the finished frame
 *    from a fresh mmap of the same buffer. */
extern void *dlsym(void *, const char *);
extern int strcmp(const char *, const char *), usleep(unsigned), munmap(void *, unsigned long);
extern long readlink(const char *, char *, unsigned long);
extern void *mmap(void *, unsigned long, int, int, int, long), *memcpy(void *, const void *, unsigned long);
extern int snprintf(char *, unsigned long, const char *, ...);

#define CHIPSET "/proc/stb/info/chipset"
#define CHIPSET_FILE "/usr/lib/x5m/grab-chipset"

static const char *map(const char *p) { return (p && !strcmp(p, CHIPSET)) ? CHIPSET_FILE : p; }
void *fopen(const char *p, const char *m) { static void *(*n)(const char *, const char *); if (!n) n = dlsym((void *)-1, "fopen"); return n(map(p), m); }
void *fopen64(const char *p, const char *m) { static void *(*n)(const char *, const char *); if (!n) n = dlsym((void *)-1, "fopen64"); return n(map(p), m); }

static int is_videocap(int fd)
{
	char link[32], target[64];
	snprintf(link, sizeof(link), "/proc/self/fd/%d", fd);
	long n = readlink(link, target, sizeof(target) - 1);
	if (n <= 0) return 0;
	target[n] = 0;
	return !strcmp(target, "/dev/amvideocap0");
}

long read(int fd, void *buf, unsigned long count)
{
	static long (*next)(int, void *, unsigned long);
	if (!next) next = dlsym((void *)-1, "read");
	long r = next(fd, buf, count);
	if (r > 0 && is_videocap(fd)) {
		usleep(60000);                  /* GE2D finishes a 1080p frame well within this */
		void *m = mmap(0, (unsigned long)r, 1, 1, fd, 0); /* PROT_READ, MAP_SHARED */
		if (m != (void *)-1) { memcpy(buf, m, (unsigned long)r); munmap(m, (unsigned long)r); }
	}
	return r;
}
