#include "runtime.h"
#include <stdio.h>
#include <poll.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/un.h>
#include <unistd.h>

/* Local user to local user only. Never put the approval ID or PIN in command
 * arguments, settings, status text, or the privileged helper protocol. */
static int exchange(const char *request, size_t length, char *reply, size_t cap) {
    struct sockaddr_un addr={.sun_family=AF_UNIX};
    snprintf(addr.sun_path,sizeof addr.sun_path,"/run/user/%u/parsec-moonlight.sock",getuid());
    int fd=socket(AF_UNIX, SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    if (fd<0) return -1;
    int result=-1;
    struct ucred peer={0};
    socklen_t n=sizeof peer;
    if (connect(fd,(struct sockaddr *)&addr,sizeof addr) ||
        getsockopt(fd,SOL_SOCKET,SO_PEERCRED,&peer,&n) || peer.uid!=getuid() ||
        send(fd,request,length,MSG_NOSIGNAL)!=(ssize_t)length) goto done;
    struct pollfd p={.fd=fd,.events=POLLIN};
    if (poll(&p,1,request[0]=='P'?32000:700)!=1) goto done;
    ssize_t r=recv(fd,reply,cap,MSG_TRUNC);
    if (r<=0 || (size_t)r>=cap) goto done;
    reply[r]=0;
    result=0;
done:
    close(fd);
    return result;
}

int ph_moonlight_reload(void) {
    char response[16];
    if (exchange("R",1,response,sizeof response)) return -1;
    if (!strcmp(response,"BUSY")) return 0;
    return !strcmp(response,"RELOAD") ? 1 : -1;
}

void ph_moonlight_refresh(ph_bridge *w) {
    struct Bridge *b=w->state;
    if (!b->sunshine) return;
    char reply[512], text[sizeof b->moon_status];
    json_t *state=exchange("S",1,reply,sizeof reply)?NULL:json_loads(reply,JSON_REJECT_DUPLICATES,NULL);
    const char *id=json_string_value(json_object_get(state,"id"));
    const char *name=json_string_value(json_object_get(state,"name"));
    const char *address=json_string_value(json_object_get(state,"address"));
    unsigned count=(unsigned)json_integer_value(json_object_get(state,"paired"));
    if (!id || strlen(id)!=32 || !name || !address) id="";
    if (!json_is_integer(json_object_get(state,"paired")))
        snprintf(text,sizeof text,"Waiting for Sunshine");
    else if (*id)
        snprintf(text,sizeof text,"%.48s  (%.48s)  |  %u waiting",name,address,
                 (unsigned)json_integer_value(json_object_get(state,"waiting")));
    else
        snprintf(text,sizeof text,"%u paired  |  Open Moonlight and select this PC",count);
    if (strcmp(w->moon_id,id)) {
        __atomic_store_n(&b->moon_generation,0,__ATOMIC_RELEASE);
        snprintf(w->moon_id,sizeof w->moon_id,"%s",id);
        if (!++w->moon_serial) ++w->moon_serial;
    }
    if (strcmp(b->moon_status,text)) snprintf(b->moon_status,sizeof b->moon_status,"%s",text);
    __atomic_store_n(&b->moon_generation,*id?w->moon_serial:0,__ATOMIC_RELEASE);
    json_decref(state);
}

void ph_moonlight_action(ph_bridge *w,unsigned action,ph_error *e) {
    struct Bridge *b=w->state;
    char msg[37]={action==14?'P':'C'}, reply[16];
    memcpy(msg+33,b->moon_pin,4);
    explicit_bzero(b->moon_pin,sizeof b->moon_pin);
    if (!b->sunshine || !*w->moon_id || !b->moon_send || b->moon_send!=w->moon_serial)
        ph_fail(e,"Moonlight request changed. Check the device again.");
    else if (action==14 && (msg[33]<'0'||msg[33]>'9'||msg[34]<'0'||msg[34]>'9'||
                            msg[35]<'0'||msg[35]>'9'||msg[36]<'0'||msg[36]>'9'))
        ph_fail(e,"Enter the four digits shown by Moonlight.");
    else {
        memcpy(msg+1,w->moon_id,32);
        if (exchange(msg,action==14?37:33,reply,sizeof reply)||strcmp(reply,"OK"))
            ph_fail(e,"Moonlight request failed. Start pairing again.");
        else
            ph_bridge_message(b,action==14?"Moonlight device paired.":"Moonlight request rejected.");
    }
    explicit_bzero(msg,sizeof msg);
    ph_moonlight_refresh(w);
}
