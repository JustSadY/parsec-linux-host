#include "runtime.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static int reloads;
int ph_moonlight_reload(void){return ++reloads>1;}

static int contains(const char *path,const char *query){
    FILE *file=fopen(path,"r");assert(file);
    char bytes[1024]={0};
    fread(bytes,1,sizeof bytes-1,file);fclose(file);
    return strstr(bytes,query)!=NULL;
}

int main(int argc,char **argv){
    static struct Bridge state={.version=BRIDGE_VERSION,.magic=0x50484f53,.sunshine=1,
        .running=1,.configured=1,.name="Test Host",.fps=30,.bitrate=100,.max_guests=4,.status="Settings test",.output="DP-3"};
    char tmp[]="/tmp/parsec-settings-XXXXXX";
    char *home=mkdtemp(tmp);
    assert(home&&setenv("HOME",home,1)==0);
    char etc[128],folder[128],path[128],backup[128];
    snprintf(etc,sizeof etc,"%s/.config",tmp);
    snprintf(folder,sizeof folder,"%s/.config/sunshine",tmp);
    snprintf(path,sizeof path,"%s/.config/sunshine/sunshine.conf",tmp);
    snprintf(backup,sizeof backup,"%s/.config/sunshine/sunshine.conf.before-parsec",tmp);
    assert(!mkdir(etc,0700)&&!mkdir(folder,0700));
    FILE *file=fopen(path,"w");assert(file);
    fputs("nvenc_preset = 4\nlocale = tr\n",file);
    fclose(file);
    ph_context ctx={0};
    ph_bridge w={.state=&state,.ctx=&ctx};
    ph_sun_load(&w);
    assert(state.sun.count==59&&state.sun.groups==11);
    struct SunField *nv=NULL,*port=NULL;
    for(int i=0;i<state.sun.count;i++){
        struct SunField *f=&state.sun.rows[i];
        assert(!f->locked);
        if(!strcmp(f->key,"nvenc_preset"))nv=f;
        if(!strcmp(f->key,"port"))port=f;
    }
    assert(nv&&port&&nv->selected==3&&nv->count==7);
    if(argc==2){
        file=fopen(argv[1],"wb");assert(file);
        assert(fwrite(&state,sizeof state,1,file)==1);fclose(file);
    }
    nv->changed=1;
    nv->selected=5;state.sun.revision++;
    ph_sun_tick(&w,10,0);ph_sun_tick(&w,10.5,0);
    assert(contains(path,"preset = 4"));
    nv->selected=2;state.sun.revision++;ph_sun_tick(&w,10.6,0);
    ph_sun_tick(&w,11,0);assert(contains(path,"preset = 4"));
    ph_sun_tick(&w,11.6,0);
    assert(contains(path,"preset = 3")&&contains(backup,"preset = 4"));
    assert(state.sun.revision==state.sun.saved&&nv->selected==2);
    ph_sun_tick(&w,14,0);assert(reloads==1&&w.sun_apply);
    ph_sun_tick(&w,19.5,0);assert(reloads==2&&!w.sun_apply);
    strcpy(port->value,"1");port->changed=1;nv->selected=5;state.sun.revision++;
    ph_sun_tick(&w,20,0);ph_sun_tick(&w,21,0);
    assert(strstr(state.sun.message,"1029")&&contains(path,"preset = 6")&&!contains(path,"port ="));
    assert(!strcmp(port->value,"1"));
    strcpy(port->value,"48989");state.sun.revision++;ph_sun_tick(&w,21.1,1);
    assert(!state.sun.message[0]&&contains(path,"port = 48989"));
    nv->selected=3;state.sun.revision++;ph_sun_tick(&w,23,1);
    assert(contains(path,"preset = 4"));
    w.read_only=1;nv->selected=6;state.sun.revision++;ph_sun_tick(&w,24,1);
    assert(contains(path,"preset = 4"));
    json_decref(w.sun_manifest);
    unlink(path);unlink(backup);rmdir(folder);rmdir(etc);rmdir(home);
    puts("Native autosave, delayed apply, busy retry, validation, closing flush and read-only checks passed.");
}
