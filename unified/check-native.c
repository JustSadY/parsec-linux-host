/* Only read pairing status. A deliberately stale decision is rejected
 * locally without sending any approval to the service. */
#include "runtime.h"
#include <stdio.h>
#include <string.h>
int main(void) {
    struct Bridge state={.sunshine=1};
    ph_bridge w={.state=&state};
    ph_error error={0};
    ph_moonlight_refresh(&w);
    if (!strstr(state.moon_status,"paired") && !strstr(state.moon_status,"waiting")) return 1;
    puts("Installed Moonlight socket reached through native Host controller");
    memset(w.moon_id,'1',32);
    w.moon_id[32]=0;
    w.moon_serial=5;
    state.moon_send=4;
    strcpy(state.moon_pin,"0101");
    ph_moonlight_action(&w,14,&error);
    if (!strstr(error.text,"request changed") || state.moon_pin[0]) return 2;
    puts("Stale approval rejected and PIN cleared locally");
    return 0;
}
