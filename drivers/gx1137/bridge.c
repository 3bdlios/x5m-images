/* X5M project modifications: Copyright (c) 2026 FARES3NZI.
 * Upstream notices and licenses remain applicable. See NOTICE-FARES3NZI.txt. */
// GX1137 OEM algorithm bridge for the supplied OpenATV 5.15.196 ABI.
// Original binary frontend stays private; only this native frontend enters DVB core.
#include <linux/module.h>
#include <linux/slab.h>
#include <linux/random.h>
#include <linux/mutex.h>
#include <linux/bug.h>
#include <linux/jiffies.h>
#include <media/dvb_frontend.h>
#include <linux/amlogic/aml_demod_common.h>

#define OLD_OPS 8
#define OLD_PROPS 0x3b0
#define OLD_PROPS_SIZE 464
#define OLD_OP(p,off,type) ((type)(*(unsigned long *)((char *)(p)+OLD_OPS+(off))))
static_assert(sizeof(struct dvb_frontend_ops)==872);
static_assert(sizeof(struct dtv_frontend_properties)==456);
static_assert(sizeof(struct demod_config)==352);
static_assert(offsetof(struct demod_config,i2c_adap)==0x40);
static_assert(offsetof(struct demod_config,tuner1)==0xa0);
static_assert(sizeof(struct mutex)==48);
static_assert(sizeof(struct i2c_msg)==16);

struct x5m_bridge {
 struct dvb_frontend fe;
 void *legacy;
 struct mutex lock;
 unsigned long tune_started;
 bool tuning;
};
static struct x5m_bridge *active;
extern unsigned char x5m_a3500_inited;
extern const unsigned char x5m_quality_context[];
extern int x5m_raw_quality(const void *,u8 *);
static void to_old(struct x5m_bridge *b);
static void from_old(struct x5m_bridge *b);
static int recalibrations;
static int x5m_recalibrate(const char *value,const struct kernel_param *kp)
{
 struct x5m_bridge *b=READ_ONCE(active); int ret; int (*f)(void *);
 if(value[0]!='1'||(value[1]&&value[1]!='\n'))return -EINVAL;
 if(!b)return -ENODEV;
 mutex_lock(&b->lock);
 f=OLD_OP(b->legacy,0x248,int (*)(void *));
 if(!f){mutex_unlock(&b->lock);return -EOPNOTSUPP;}
 to_old(b);
 x5m_a3500_inited=0;
 ret=f(b->legacy);
 from_old(b);recalibrations++;
 mutex_unlock(&b->lock);
 pr_info("gx1137_x5m: explicit OEM tuner recalibration #%d result=%d initialized=%u\n",recalibrations,ret,x5m_a3500_inited);
 return ret;
}
module_param_call(recalibrate,x5m_recalibrate,param_get_int,&recalibrations,0600);
extern void *x5m_raw_attach(const struct demod_config *);
unsigned long x5m_legacy_canary;
const char x5m_legacy_cfi_marker[8];
// The destination kernel has no Clang CFI. This adapts only OEM local callsites.
void x5m_legacy_cfi(u64 type, void *target, void *diag) {}
void __noreturn x5m_legacy_stack_fail(void) { BUG(); for (;;) cpu_relax(); }
void *x5m_legacy_alloc_trace(void *cache, gfp_t flags, size_t size)
{ return kmalloc(size, flags); }
static void to_old(struct x5m_bridge *b)
{ memcpy((char *)b->legacy+OLD_PROPS,&b->fe.dtv_property_cache,sizeof(b->fe.dtv_property_cache)); }
static void from_old(struct x5m_bridge *b)
{ memcpy(&b->fe.dtv_property_cache,(char *)b->legacy+OLD_PROPS,sizeof(b->fe.dtv_property_cache)); }
#define BRIDGE0(name,offset) \
static int name(struct dvb_frontend *fe) { \
 struct x5m_bridge *b=fe->demodulator_priv; int ret=0; \
 int (*f)(void *)=OLD_OP(b->legacy,offset,int (*)(void *)); \
 mutex_lock(&b->lock); to_old(b); if(f)ret=f(b->legacy); from_old(b); mutex_unlock(&b->lock); return ret; }
#define BRIDGE1(name,offset,T) \
static int name(struct dvb_frontend *fe,T arg) { \
 struct x5m_bridge *b=fe->demodulator_priv; int ret=0; \
 int (*f)(void *,T)=OLD_OP(b->legacy,offset,int (*)(void *,T)); \
 mutex_lock(&b->lock); to_old(b); if(f)ret=f(b->legacy,arg); from_old(b); mutex_unlock(&b->lock); return ret; }
BRIDGE0(x5m_demod_init,0xe0)
// DVB core calls demod.init followed by tuner.init on the OEM frontend.
// The private frontend must receive the same lifecycle calls.
static int x5m_tuner_init(struct dvb_frontend *fe)
{
 struct x5m_bridge *b=fe->demodulator_priv; int ret=0;
 int (*f)(void *);
 mutex_lock(&b->lock); to_old(b);
 f=OLD_OP(b->legacy,0x248,int (*)(void *));
 if(f)ret=f(b->legacy);
 from_old(b); mutex_unlock(&b->lock);
 pr_info("gx1137_x5m: OEM tuner init callback %s, result=%d\n",f?"called":"absent",ret);
 return ret;
}
static int x5m_init(struct dvb_frontend *fe)
{ return x5m_demod_init(fe); }
BRIDGE0(x5m_sleep,0xe8)
static void x5m_wait_for_lock(struct x5m_bridge *b,enum fe_status *status)
{
 // OEM reports TIMEDOUT while acquisition is still in progress. The old
 // working userspace waited five seconds; enforce that at the native ABI.
 if(b->tuning && time_before(jiffies,b->tune_started+5*HZ) &&
    (*status&FE_TIMEDOUT) && !(*status&FE_HAS_LOCK)) *status&=~FE_TIMEDOUT;
}
static int x5m_set_frontend(struct dvb_frontend *fe)
{
 struct x5m_bridge *b=fe->demodulator_priv;int ret;
 int (*f)(void *)=OLD_OP(b->legacy,0x108,int (*)(void *));
 mutex_lock(&b->lock);to_old(b);b->tune_started=jiffies;b->tuning=true;
 ret=f?f(b->legacy):-EOPNOTSUPP;from_old(b);mutex_unlock(&b->lock);return ret;
}
BRIDGE0(x5m_reset_overload,0x148)
static int x5m_read_status(struct dvb_frontend *fe,enum fe_status *status)
{
 struct x5m_bridge *b=fe->demodulator_priv;int ret;
 int (*f)(void *,enum fe_status *)=OLD_OP(b->legacy,0x120,int (*)(void *,enum fe_status *));
 mutex_lock(&b->lock);to_old(b);*status=0;ret=f?f(b->legacy,status):-EOPNOTSUPP;
 x5m_wait_for_lock(b,status);from_old(b);mutex_unlock(&b->lock);return ret;
}
BRIDGE1(x5m_read_ber,0x128,u32 *)
static int x5m_read_strength(struct dvb_frontend *fe,u16 *strength)
{
 struct x5m_bridge *b=fe->demodulator_priv;int ret;u16 raw=0;
 int (*f)(void *,u16 *)=OLD_OP(b->legacy,0x130,int (*)(void *,u16 *));
 mutex_lock(&b->lock);to_old(b);ret=f?f(b->legacy,&raw):-EOPNOTSUPP;
 *strength=DIV_ROUND_CLOSEST((u32)min_t(u16,raw,100)*65535,100);
 from_old(b);mutex_unlock(&b->lock);return ret;
}
BRIDGE1(x5m_read_snr,0x138,u16 *)
BRIDGE1(x5m_read_ucblocks,0x140,u32 *)
BRIDGE1(x5m_send_master,0x150,struct dvb_diseqc_master_cmd *)
BRIDGE1(x5m_recv_slave,0x158,struct dvb_diseqc_slave_reply *)
BRIDGE1(x5m_send_burst,0x160,enum fe_sec_mini_cmd)
BRIDGE1(x5m_set_tone,0x168,enum fe_sec_tone_mode)
BRIDGE1(x5m_set_voltage,0x170,enum fe_sec_voltage)
BRIDGE1(x5m_gate,0x188,int)
static int x5m_get_frontend(struct dvb_frontend *fe,struct dtv_frontend_properties *p)
{
 struct x5m_bridge *b=fe->demodulator_priv; u64 oldprops[OLD_PROPS_SIZE/8]; int ret=0;
 int (*f)(void *,void *)=OLD_OP(b->legacy,0x118,int (*)(void *,void *));
 mutex_lock(&b->lock);to_old(b);memcpy(oldprops,(char *)b->legacy+OLD_PROPS,sizeof(oldprops));
 if(f)ret=f(b->legacy,oldprops);memcpy(p,oldprops,sizeof(*p));
 {
  enum fe_status status=0;u16 raw=0;int r;
  int (*st)(void *,enum fe_status *)=OLD_OP(b->legacy,0x120,int (*)(void *,enum fe_status *));
  int (*snr)(void *,u16 *)=OLD_OP(b->legacy,0x138,int (*)(void *,u16 *));
  int (*str)(void *,u16 *)=OLD_OP(b->legacy,0x130,int (*)(void *,u16 *));
  p->cnr.len=2;p->cnr.stat[0].scale=FE_SCALE_NOT_AVAILABLE;
  p->cnr.stat[1].scale=FE_SCALE_NOT_AVAILABLE;
  p->strength.len=1;p->strength.stat[0].scale=FE_SCALE_NOT_AVAILABLE;
  r=st?st(b->legacy,&status):-EOPNOTSUPP;
  if(!r && (status&FE_HAS_LOCK)) {
   if(snr && !snr(b->legacy,&raw)) {
    p->cnr.stat[0].scale=FE_SCALE_DECIBEL;
    p->cnr.stat[0].svalue=(s64)raw*10;
    /* Match Enigma2's legacy satellite scale: 16 dB = full scale.
     * Preserve integer truncation and saturation from calculateSignalQuality. */
    p->cnr.stat[1].scale=FE_SCALE_RELATIVE;
    p->cnr.stat[1].uvalue=raw>=1600?65535:(u32)raw*65535/1600;
   }
   if(str && !str(b->legacy,&raw)) {p->strength.stat[0].scale=FE_SCALE_RELATIVE;p->strength.stat[0].uvalue=DIV_ROUND_CLOSEST((u32)min_t(u16,raw,100)*65535,100);}
  }
 }
 mutex_unlock(&b->lock);return ret;
}
static enum dvbfe_algo x5m_algo(struct dvb_frontend *fe) { return DVBFE_ALGO_HW; }
static int x5m_tune(struct dvb_frontend *fe,bool retune,unsigned int flags,unsigned int *delay,enum fe_status *status)
{
 struct x5m_bridge *b=fe->demodulator_priv;int ret;
 int (*f)(void *,bool,unsigned int,unsigned int *,enum fe_status *)=OLD_OP(b->legacy,0xf8,int (*)(void *,bool,unsigned int,unsigned int *,enum fe_status *));
 mutex_lock(&b->lock);to_old(b);
 if(retune){b->tune_started=jiffies;b->tuning=true;}
 *status=0;ret=f?f(b->legacy,retune,flags,delay,status):-EOPNOTSUPP;
 x5m_wait_for_lock(b,status);from_old(b);mutex_unlock(&b->lock);return ret;
}
static void x5m_release(struct dvb_frontend *fe)
{
 struct x5m_bridge *b=fe->demodulator_priv;
 void (*f)(void *)=OLD_OP(b->legacy,0xd0,void (*)(void *));
 void (*tf)(void *)=OLD_OP(b->legacy,offsetof(struct dvb_frontend_ops,tuner_ops)+offsetof(struct dvb_tuner_ops,release),void (*)(void *));
 mutex_lock(&b->lock);if(active==b)WRITE_ONCE(active,NULL);if(tf)tf(b->legacy);if(f)f(b->legacy);mutex_unlock(&b->lock);kfree(b);
}
static struct dvb_frontend *x5m_attach(const struct demod_config *config)
{
 struct x5m_bridge *b;void *old;struct demod_config cfg;
 if (!config || !config->i2c_adap || READ_ONCE(active))return NULL;
 cfg=*config;
 // Preserve the OEM BM201 satellite tuner1 wiring when the target parser
 // does not know its a3500c_tuner name. No I2C address probing is done.
 if(!cfg.tuner1.i2c_adap)cfg.tuner1.i2c_adap=cfg.i2c_adap;
 if(!cfg.tuner1.i2c_addr)cfg.tuner1.i2c_addr=0x1e;
 b=kzalloc(sizeof(*b),GFP_KERNEL);if(!b)return NULL;
 mutex_init(&b->lock);old=x5m_raw_attach(&cfg);if(!old){kfree(b);return NULL;}
 b->legacy=old;memcpy(&b->fe.ops.info,(char *)old+OLD_OPS,sizeof(b->fe.ops.info));
 memcpy(b->fe.ops.delsys,(char *)old+OLD_OPS+164,sizeof(b->fe.ops.delsys));
 strscpy(b->fe.ops.info.name,"GX1137",sizeof(b->fe.ops.info.name));
 b->fe.ops.release=x5m_release;b->fe.ops.init=x5m_init;b->fe.ops.sleep=x5m_sleep;
 b->fe.ops.tune=x5m_tune;b->fe.ops.get_frontend_algo=x5m_algo;b->fe.ops.set_frontend=x5m_set_frontend;b->fe.ops.get_frontend=x5m_get_frontend;
 b->fe.ops.read_status=x5m_read_status;b->fe.ops.read_ber=x5m_read_ber;b->fe.ops.read_signal_strength=x5m_read_strength;b->fe.ops.read_snr=x5m_read_snr;b->fe.ops.read_ucblocks=x5m_read_ucblocks;
 b->fe.ops.diseqc_reset_overload=x5m_reset_overload;b->fe.ops.diseqc_send_master_cmd=x5m_send_master;b->fe.ops.diseqc_recv_slave_reply=x5m_recv_slave;
 b->fe.ops.diseqc_send_burst=x5m_send_burst;b->fe.ops.set_tone=x5m_set_tone;b->fe.ops.set_voltage=x5m_set_voltage;b->fe.ops.i2c_gate_ctrl=x5m_gate;
 b->fe.ops.tuner_ops.init=x5m_tuner_init;
 b->fe.demodulator_priv=b;WRITE_ONCE(active,b);
 pr_info("gx1137_x5m: attached OEM GX1137, addr=%02x\n",config->i2c_addr);return &b->fe;
}
static int __init x5m_module_init(void)
{
 int ret;get_random_bytes(&x5m_legacy_canary,sizeof(x5m_legacy_canary));
 ret=demod_attach_register_cb(AM_DTV_DEMOD_DUMMY,x5m_attach);
 if(ret){pr_err("gx1137_x5m: callback registration failed: %d\n",ret);return ret;}
 pr_info("gx1137_x5m: OEM frontend bridge registered on dummy demod slot; experimental\n");
 return 0;
}
// No exit handler: callback lifetime must outlive every frontend reference.
module_init(x5m_module_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Experimental X5M GX1137 OEM algorithm bridge for OpenATV 5.15.196");
MODULE_VERSION("0.7");
