/* Render with the same native controls as the other Host preferences. */
static unsigned char sun_lower(unsigned char c) {
    return c>='A' && c<='Z' ? c+32:c;
}
static int sun_match(const char *text_value,const char *filter) {
    if (!*filter) return 1;
    for (;*text_value;++text_value) {
        unsigned i=0;
        while (filter[i] && sun_lower(text_value[i])==sun_lower(filter[i])) ++i;
        if (!filter[i]) return 1;
    }
    return 0;
}
static void sun_field(float width, struct SunPage *p, struct SunField *f) {
    float padding=row(width,f->title,f->hint);
    int edited=0;
    if (f->count>0 && f->count<=SUN_CHOICES) {
        const char *choices[SUN_CHOICES];
        for (int i=0;i<f->count;++i) choices[i]=f->labels[i];
        if (f->selected<0 || f->selected>=f->count) f->selected=f->initial;
        edited=combo("",&f->selected,choices,f->count,-1);
    } else {
        edited=input("",f->fallback,f->value,sizeof f->value,0,0,0);
    }
    if (edited) {
        f->changed=1;
        __atomic_add_fetch(&p->revision,1,__ATOMIC_RELEASE);
    }
    finish(width,padding);
}

static int sun_settings(float width,struct Bridge *b) {
    struct SunPage *p=&b->sun;
    if (p->groups<2 || p->groups>SUN_GROUPS || p->count<1 || p->count>SUN_FIELDS) {
        if (p->message[0]) {text(p->message,0);gap(18);}
        return 0;
    }
    const char *names[SUN_GROUPS];
    for (int i=0;i<p->groups;i++) names[i]=p->names[i];
    if (p->group<0 || p->group>=p->groups)p->group=0;
    float padding=row(width,"Settings section","Choose Parsec Host or a Sunshine category.");
    if (combo("",&p->group,names,p->groups,-1)) p->filter[0]=0;
    finish(width,padding);
    if (!p->group) return 0;

    padding=row(width,"Search Sunshine","Search every category by setting name.");
    input("","Search settings",p->filter,sizeof p->filter,0,0,0);
    p->filter[sizeof p->filter-1]=0;
    finish(width,padding);

    int matches=0,last=-1;
    for(int i=0;i<p->count;i++) {
        struct SunField *f=&p->rows[i];
        if(f->locked || f->group<=0 || f->group>=p->groups)continue;
        if(*p->filter) {
            if(!sun_match(f->key,p->filter) && !sun_match(f->title,p->filter) &&
               !sun_match(names[f->group],p->filter))continue;
            if(last!=f->group){text(names[f->group],0);gap(16);last=f->group;}
        } else if(f->group!=p->group)continue;
        sun_field(width,p,f);
        matches++;
    }
    if(!matches)text("No matching settings.",0);
    return 1;
}
