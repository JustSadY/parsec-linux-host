#ifndef PARSEC_HOST_BRIDGE_H
#define PARSEC_HOST_BRIDGE_H
#include <stdint.h>
#define SUN_FIELDS 104
#define SUN_GROUPS 14
#define SUN_CHOICES 24
struct SunField {
    char key[64], title[80], hint[160], value[4096], fallback[128];
    char labels[SUN_CHOICES][56];
    int32_t group, locked, count, selected, initial, standard, changed;
};
struct SunPage {
    int32_t count, groups, group;
    uint32_t revision, saved;
    char names[SUN_GROUPS][64], filter[64], message[256];
    struct SunField rows[SUN_FIELDS];
};
struct Bridge {
    uint32_t magic, version, seq, ack, action, configured, running, busy;
    char status[256], name[128], output[64];
    int32_t fps, bitrate, codec, quality, autostart;
    char gpu[32];
    int32_t encoder, conversion, full_fps, mute_speakers, clipboard;
    uint32_t gpu_count;
    char gpu_ids[8][32], gpu_labels[8][96];
    /* Friend share link. share_enabled mirrors the service state; share_link
     * holds https://parsec.gg/g/<peer_id>/<secret>/ once the host registers. */
    int32_t share_enabled;
    char share_link[256];
    /* The live room from lowlatd's local tray channel. Titles and details are
     * formatted by the launcher; the page only draws them. kick_guest is the
     * id the page asks to remove with action 10. */
    uint32_t guest_count;
    uint32_t guest_ids[8];
    char guest_titles[8][80], guest_details[8][64], guest_kick[8][24];
    uint32_t kick_guest;
    char stream[96];
    /* Whether each listed GPU has a connected display and so can capture.
     * GPUs without one are listed after the others, labelled, and the page
     * does not select them. */
    int32_t gpu_usable[8];
    /* The service's exact registration, never an account-wide guess. */
    char host_peer_id[32], share_secret[65];
    uint32_t guest_user_ids[8];
    char guest_names[8][32];
    uint8_t guest_permissions[8][3];
    uint32_t pending_count;
    uint64_t pending_ids[8];
    uint32_t pending_user_ids[8];
    char pending_names[8][32];
    uint64_t decision_id;
    uint32_t permissions_guest;
    uint8_t permissions_value[3];
    char encoding_gpu[32];
    int32_t gpu_encoding_ok[8];
    /* Parsec host options that map onto existing lowlatd flags. port is the
     * text the page edits; empty means lowlatd's own start port. */
    int32_t max_guests, exclusive_input;
    char port[8];
    /* The desktop's PulseAudio outputs, by monitor source. audio_device is
     * "auto" for the default output. A configured device that is gone is
     * still listed, labelled, so the page never shows a silent substitute. */
    char audio_device[128];
    uint32_t audio_count;
    char audio_ids[8][128], audio_labels[8][96];
    uint32_t sunshine, moon_generation, moon_edit, moon_send;
    char moon_status[160], moon_pin[8];
    struct SunPage sun;
};
#define BRIDGE_VERSION 11
#define BRIDGE_GUESTS_MAX 8
#endif
