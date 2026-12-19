/* The manifest and revision stay with the unprivileged controller. Only
 * user-editable values and list indexes cross back from the Host page. */
#include "runtime.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef SUN_SETTINGS_SCRIPT
#define SUN_SETTINGS_SCRIPT "/usr/lib/parsec-sunshine/sun_settings.py"
#endif

static const char *str(json_t *obj, const char *key) {
    const char *s=json_string_value(json_object_get(obj,key));
    return s?s:"";
}

static void message(struct SunPage *page, const char *s) {
    snprintf(page->message,sizeof page->message,"%s",s);
    for(char *p=page->message;*p;p++) if (*p=='%' || *p<' ') *p=' ';
}

static int publish(struct SunPage *page, json_t *data) {
    json_t *groups=json_object_get(data,"groups"), *rows=json_object_get(data,"rows");
    if(!json_array_size(groups)||json_array_size(groups)>=SUN_GROUPS||
       !json_array_size(rows)||json_array_size(rows)>SUN_FIELDS) return -1;
    size_t i,j;
    json_t *row,*v;
    snprintf(page->names[0],64,"Parsec Host");
    json_array_foreach(groups,i,v) {
        if(!json_is_string(v))return -1;
        snprintf(page->names[i+1],64,"Sunshine  /  %s",json_string_value(v));
    }
    json_array_foreach(rows,i,row) {
        struct SunField *f=page->rows+i;
        memset(f,0,sizeof *f);
        f->group=(int)json_integer_value(json_object_get(row,"group"));
        f->locked=json_is_true(json_object_get(row,"locked"));
        json_t *choices=json_object_get(row,"choices"), *labels=json_object_get(row,"labels");
        if(f->group<1||(size_t)f->group>json_array_size(groups)||
           json_array_size(choices)!=json_array_size(labels)||json_array_size(choices)>SUN_CHOICES||
           strlen(str(row,"value"))>=sizeof f->value) return -1;
        snprintf(f->title,sizeof f->title,"%s",str(row,"title"));
        snprintf(f->key,sizeof f->key,"%s",str(row,"key"));
        snprintf(f->hint,sizeof f->hint,"%s",str(row,"hint"));
        snprintf(f->value,sizeof f->value,"%s",str(row,"value"));
        snprintf(f->fallback,sizeof f->fallback,"%s",str(row,"default"));
        f->count=(int)json_array_size(choices);
        json_array_foreach(choices,j,v) {
            const char *label=json_string_value(json_array_get(labels,j));
            const char *value=json_string_value(v);
            if(!value||!label)return -1;
            snprintf(f->labels[j],sizeof f->labels[j],"%s",label);
            if(!strcmp(value,f->value))f->initial=f->selected=(int)j;
            if(!strcmp(value,f->fallback))f->standard=(int)j;
        }
        if(f->locked)return -1;
    }
    page->count=(int)json_array_size(rows);
    page->groups=1+(int)json_array_size(groups);
    message(page,"");
    return 0;
}

static int collect(ph_bridge *w,json_t *changes) {
    struct SunPage *page=&w->state->sun;
    json_t *row;size_t i;
    json_array_foreach(json_object_get(w->sun_manifest,"rows"),i,row){
        struct SunField *f=page->rows+i;
        if(!f->changed||json_is_true(json_object_get(row,"locked")))continue;
        json_t *values=json_object_get(row,"choices");
        const char *value=f->value;
        if(json_array_size(values)){
            value=json_string_value(json_array_get(values,(size_t)f->selected));
            if(!value)return -1;
        } else if(!memchr(f->value,0,sizeof f->value))return -1;
        if(strcmp(value,str(row,"value")) && json_object_set_new(changes,str(row,"key"),json_string(value)))return -1;
    }
    return 0;
}

static json_t *settings_request(ph_bridge *w,const char *action,json_t *changes) {
    json_t *request=json_pack("{s:s,s:s,s:O,s:b}","action",action,"revision",
        str(w->sun_manifest,"revision"),"changes",changes,"editable",1);
    char *input=json_dumps(request,JSON_COMPACT);
    json_decref(request);
    char *argv[]={"/usr/bin/python3","-I","-S","-B",SUN_SETTINGS_SCRIPT,NULL};
    ph_process proc={0};
    ph_error e={0};
    json_t *data=NULL;
    // Saving is local and bounded. Allow the final edits to finish on exit.
    ph_context ctx=*w->ctx;
    ctx.cancel=NULL;
    if(input && !ph_run(&ctx,argv,input,NULL,4,&proc,&e) && proc.code==0)
        data=json_loads(proc.out,JSON_REJECT_DUPLICATES,NULL);
    if(!data || *str(data,"error")){
        message(&w->state->sun,data?str(data,"error"):"Cannot read or write Sunshine settings.");
        json_decref(data);
        data=NULL;
    }
    ph_process_free(&proc);
    free(input);
    return data;
}

void ph_sun_load(ph_bridge *w) {
    json_t *empty=json_object();
    json_t *data=settings_request(w,"load",empty);
    json_decref(empty);
    if(!data)return;
    if(publish(&w->state->sun,data)){
        message(&w->state->sun,"Unsupported Sunshine settings format.");
        json_decref(data);
        return;
    }
    w->sun_manifest=data;
}

static void save_edits(ph_bridge *w,uint32_t rev,double now) {
    struct SunPage *page=&w->state->sun;
    json_t *changes=json_object();
    if(collect(w,changes)) {
        message(page,"Invalid setting. Check your selection.");
        json_decref(changes);
        return;
    }
    if(rev!=__atomic_load_n(&page->revision,__ATOMIC_ACQUIRE)){
        json_decref(changes);
        return;
    }
    w->sun_attempted=rev;
    if(json_object_size(changes)){
        json_t *data=settings_request(w,"save",changes);
        json_decref(changes);
        if(!data)return;
        if(strcmp(str(w->sun_manifest,"revision"),str(data,"revision")))w->sun_apply=now+1.5;
        // Never overwrite a focused text box with a delayed save reply.
        // Retain indexes from the initial manifest, even for custom values.
        json_t *row;size_t i;
        json_array_foreach(json_object_get(w->sun_manifest,"rows"),i,row){
            json_t *saved=json_array_get(json_object_get(data,"rows"),i);
            if(!strcmp(str(row,"key"),str(saved,"key")))
                json_object_set(row,"value",json_object_get(saved,"value"));
        }
        json_object_set(w->sun_manifest,"revision",json_object_get(data,"revision"));
        message(page,str(data,"validation"));
        json_decref(data);
    } else {
        json_decref(changes);
        message(page,"");
    }
    __atomic_store_n(&page->saved,rev,__ATOMIC_RELEASE);
}

void ph_sun_tick(ph_bridge *w,double now,int closing) {
    if(!w->sun_manifest || w->read_only)return;
    struct SunPage *page=&w->state->sun;
    uint32_t rev=__atomic_load_n(&page->revision,__ATOMIC_ACQUIRE);
    if(w->sun_seen!=rev){
        w->sun_seen=rev;
        w->sun_deadline=now+0.85;
        message(page,"");
    }
    if(rev!=w->sun_attempted){
        if(!closing && now<w->sun_deadline)return;
        save_edits(w,rev,now);
    }
    if(w->sun_apply && (closing || now>=w->sun_apply)){
        if(!w->state->running || ph_moonlight_reload()==1) {
            w->sun_apply=0;
        } else {
            // An active Moonlight session or pending PIN must not be interrupted.
            w->sun_apply=now+5;
        }
    }
}
