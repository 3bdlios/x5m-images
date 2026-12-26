/* X5M project modifications: Copyright (c) 2026 FARES3NZI.
 * Upstream notices and licenses remain applicable. See NOTICE-FARES3NZI.txt. */
extern void *dlsym(void *,const char *);
extern int strcmp(const char *,const char *);
extern const char *snd_ctl_elem_value_get_name(const void *);
void snd_ctl_elem_value_set_enumerated(void *v,unsigned int index,unsigned int value)
{
 static void (*next)(void *,unsigned int,unsigned int);
 if(!next)next=dlsym((void *)-1,"snd_ctl_elem_value_set_enumerated");
 if(!strcmp(snd_ctl_elem_value_get_name(v),"HDMITX Audio Source Select")&&value==0)value=3;
 next(v,index,value);
}
