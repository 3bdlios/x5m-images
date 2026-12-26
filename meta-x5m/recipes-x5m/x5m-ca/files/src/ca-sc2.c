/* X5M project modifications: Copyright (c) 2026 FARES3NZI.
 * Upstream notices and licenses remain applicable. See NOTICE-FARES3NZI.txt. */
/* DVB CSA2 interoperability for the vendor SC2 CA API. No keys are logged. */
/* Constant-CW systems (BISS, CAID 26xx) carry no ECM: their ECM PID is 0x1FFF. OSCam opens a
 * section filter on it all the same; the SC2 demux refuses PID 0x1FFF (EINVAL), OSCam retries
 * every second with a new descriptor until the demux has none left (EMFILE) and the channel
 * stays scrambled. As on other demuxes, the filter is accepted and simply never delivers. */
extern void *dlsym(void *,const char *);
extern int open(const char *,int,...),close(int),readlink(const char *,char *,unsigned long);
extern int snprintf(char *,unsigned long,const char *,...),strcmp(const char *,const char *);
extern void *memcpy(void *,const void *,unsigned long),*memset(void *,int,unsigned long);
extern int *__errno_location(void);
extern int pthread_mutex_lock(void *),pthread_mutex_unlock(void *);
static unsigned long lock[6];
static int (*real_ioctl)(int,unsigned long,...),(*real_close)(int);
struct sc2 {unsigned cmd,p[5];};
struct oldpid {unsigned pid;int index;};
struct oldkey {unsigned index,parity;unsigned char cw[8];};
struct oldmode {unsigned index,algo,cipher;};
struct keyalloc {unsigned iv,index;};
struct keyconfig {unsigned index,user,algo,ext;};
struct keydata {unsigned index,len;unsigned char data[32];};
struct entry {int active;unsigned pid,index,slot;};
struct keypair {unsigned handles[2];int valid[2];};
struct context {int used,fd,keyfd;struct entry entries[64];struct keypair keys[32];};
static struct context contexts[16];
static void init(void) {
 if(!real_ioctl)real_ioctl=dlsym((void *)-1,"ioctl");
 if(!real_close)real_close=dlsym((void *)-1,"close");
}
static int fail(int err){*__errno_location()=err;return -1;}
static struct context *context(int fd) {
 int i;char path[64],target[128];
 for(i=0;i<16;i++)if(contexts[i].used&&contexts[i].fd==fd)return &contexts[i];
 snprintf(path,sizeof(path),"/proc/self/fd/%d",fd);
 int n=readlink(path,target,sizeof(target)-1);if(n<0)return 0;target[n]=0;
 /* Every demux has its corresponding CA device, including live TV on ca1. */
 const char prefix[]="/dev/dvb/adapter0/ca";
 for(i=0;prefix[i];i++)if(target[i]!=prefix[i])return 0;
 unsigned dev=0;int digits=0;
 for(;target[i];i++){if(target[i]<'0'||target[i]>'9')return 0;dev=dev*10+target[i]-'0';digits++;}
 if(!digits||dev>16)return 0;
 for(i=0;i<16;i++)if(!contexts[i].used){
  contexts[i].used=1;contexts[i].fd=fd;contexts[i].keyfd=-1;return &contexts[i];
 }
 return 0;
}
static int native(struct context *c,struct sc2 *s){return real_ioctl(c->fd,0xc0186fc9UL,s);}
static int apply_keys(struct context *c,struct entry *e) {
 unsigned p;struct keypair *k=&c->keys[e->index];
 for(p=0;p<2;p++)if(k->valid[p]){
  struct sc2 s={2,{e->slot,p?2:0,k->handles[p],0,0}};
  if(native(c,&s)<0)return -1;
 }
 return 0;
}
static int set_pid(struct context *c,struct oldpid *p) {
 unsigned i;
 if(p->pid>8191)return fail(22);
 for(i=0;i<64;i++)if(c->entries[i].active&&c->entries[i].pid==p->pid){
  struct sc2 s={1,{c->entries[i].slot,0,0,0,0}};
  if(native(c,&s)<0)return -1;
  c->entries[i].active=0;
 }
 if(p->index<0)return 0;
 if(p->index>=32)return fail(95);
 for(i=0;i<64;i++)if(!c->entries[i].active){
  struct sc2 s={0,{p->pid,4,0,0,0}}; /* CSA2, common descrambler, single pass */
  if(native(c,&s)<0)return -1;
  struct entry *e=&c->entries[i];e->active=1;e->pid=p->pid;e->index=p->index;e->slot=s.p[3];
  return apply_keys(c,e);
 }
 return fail(28);
}
static int set_key(struct context *c,struct oldkey *k) {
 unsigned i,p=k->parity;
 if(k->index>=32||p>1)return fail(22);
 if(c->keyfd<0)c->keyfd=open("/dev/key",2|524288);
 if(c->keyfd<0)return -1;
 struct keypair *pair=&c->keys[k->index];
 if(!pair->valid[p]){
  struct keyalloc a={0,0};
  if(real_ioctl(c->keyfd,0xc0086f40UL,&a)<0)return -1;
  struct keyconfig cfg={a.index,1,3,0}; /* network descrambling, CSA2 */
  if(real_ioctl(c->keyfd,0x80106f43UL,&cfg)<0){
   int err=*__errno_location();real_ioctl(c->keyfd,0x6f41UL,(unsigned long)a.index);return fail(err);
  }
  pair->handles[p]=a.index;pair->valid[p]=1;
 }
 struct keydata data={pair->handles[p],8,{0}};
 memcpy(data.data,k->cw,8);
 int ret=real_ioctl(c->keyfd,0x80286f42UL,&data);
 volatile unsigned char *wipe=(volatile unsigned char *)&data;
 for(i=0;i<sizeof(data);i++)wipe[i]=0;
 if(ret<0)return ret;
 for(i=0;i<64;i++)if(c->entries[i].active&&c->entries[i].index==k->index)
  if(apply_keys(c,&c->entries[i])<0)return -1;
 return 0;
}
#define DMX_START 0x6f29UL
#define DMX_STOP 0x6f2aUL
#define DMX_SET_FILTER 0x403c6f2bUL
#define NULL_PID 0x1FFF
static int idle[64]; /* demux descriptors with an accepted 0x1FFF filter (+1, 0 = free) */
static int is_demux(int fd) {
 char path[64],target[128];
 snprintf(path,sizeof(path),"/proc/self/fd/%d",fd);
 int n=readlink(path,target,sizeof(target)-1);if(n<0)return 0;target[n]=0;
 const char prefix[]="/dev/dvb/adapter0/demux";
 for(int i=0;prefix[i];i++)if(target[i]!=prefix[i])return 0;
 return 1;
}
static int idle_slot(int fd){for(int i=0;i<64;i++)if(idle[i]==fd+1)return i;return -1;}
static void idle_drop(int fd){int i=idle_slot(fd);if(i>=0)idle[i]=0;}
int ioctl(int fd,unsigned long q,void *arg) {
 init();
 if(q==DMX_SET_FILTER&&arg){
  pthread_mutex_lock(lock);
  int fake=*(unsigned short *)arg==NULL_PID&&is_demux(fd);
  if(fake){if(idle_slot(fd)<0)for(int i=0;i<64;i++)if(!idle[i]){idle[i]=fd+1;break;}}
  else idle_drop(fd);
  pthread_mutex_unlock(lock);
  if(fake)return 0;
  return real_ioctl(fd,q,arg);
 }
 if(q==DMX_START||q==DMX_STOP){
  pthread_mutex_lock(lock);int fake=idle_slot(fd)>=0;pthread_mutex_unlock(lock);
  if(fake)return 0;
  return real_ioctl(fd,q,arg);
 }
 if(q!=0x40086f87UL&&q!=0x40106f86UL&&q!=0x400c6f88UL)return real_ioctl(fd,q,arg);
 pthread_mutex_lock(lock);struct context *c=context(fd);int ret;
 if(!c)ret=real_ioctl(fd,q,arg);
 else if(!arg)ret=fail(14);
 else if(q==0x40086f87UL)ret=set_pid(c,arg);
 else if(q==0x40106f86UL)ret=set_key(c,arg);
 else {struct oldmode *m=arg;ret=(m->index<32&&m->algo==0)?0:fail(95);}
 int err=*__errno_location();pthread_mutex_unlock(lock);*__errno_location()=err;return ret;
}
int close(int fd) {
 init();pthread_mutex_lock(lock);
 idle_drop(fd);
 for(unsigned j=0;j<16;j++)if(contexts[j].used&&contexts[j].fd==fd){
  struct context *c=&contexts[j];
  for(unsigned i=0;i<64;i++)if(c->entries[i].active){struct sc2 s={1,{c->entries[i].slot,0,0,0,0}};native(c,&s);}
  if(c->keyfd>=0){
   for(unsigned i=0;i<32;i++)for(unsigned p=0;p<2;p++)if(c->keys[i].valid[p])
    real_ioctl(c->keyfd,0x6f41UL,(unsigned long)c->keys[i].handles[p]);
   real_close(c->keyfd);
  }
  memset(c,0,sizeof(*c));break;
 }
 pthread_mutex_unlock(lock);return real_close(fd);
}
/* Release allocated key slots on a normal daemon exit as well as close(). */
__attribute__((destructor)) static void cleanup(void) {
 for(unsigned i=0;i<16;i++)if(contexts[i].used)close(contexts[i].fd);
}
