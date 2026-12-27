/* Like NAM, restores its state through the worker: the value is only current, and only
   saved, once the host has delivered the worker's response. */
#include <stdlib.h>
#include <string.h>
#include <lv2/atom/atom.h>
#include <lv2/core/lv2.h>
#include <lv2/state/state.h>
#include <lv2/urid/urid.h>
#include <lv2/worker/worker.h>

typedef struct {
    const LV2_Worker_Schedule* schedule;
    LV2_URID key, atom_Int;
    int32_t value;
} Plugin;

static LV2_Handle instantiate(const LV2_Descriptor* d, double rate, const char* path, const LV2_Feature* const* features)
{
    (void)d; (void)rate; (void)path;
    Plugin* self = calloc(1, sizeof(Plugin));
    for (int i = 0; features[i]; ++i) {
        if (!strcmp(features[i]->URI, LV2_WORKER__schedule))
            self->schedule = features[i]->data;
        else if (!strcmp(features[i]->URI, LV2_URID__map)) {
            const LV2_URID_Map* map = features[i]->data;
            self->key = map->map(map->handle, "urn:test:worker-state#value");
            self->atom_Int = map->map(map->handle, LV2_ATOM__Int);
        }
    }
    return self;
}

static void connect_port(LV2_Handle h, uint32_t port, void* data) { (void)h; (void)port; (void)data; }
static void run(LV2_Handle h, uint32_t n) { (void)h; (void)n; }

static LV2_Worker_Status work(LV2_Handle h, LV2_Worker_Respond_Function respond, LV2_Worker_Respond_Handle handle, uint32_t size, const void* data)
{
    (void)h;
    return respond(handle, size, data);
}

static LV2_Worker_Status work_response(LV2_Handle h, uint32_t size, const void* data)
{
    memcpy(&((Plugin*)h)->value, data, size);
    return LV2_WORKER_SUCCESS;
}

static LV2_State_Status save(LV2_Handle h, LV2_State_Store_Function store, LV2_State_Handle handle, uint32_t flags, const LV2_Feature* const* features)
{
    (void)flags; (void)features;
    Plugin* self = h;
    if (!self->value)
        return LV2_STATE_SUCCESS;
    return store(handle, self->key, &self->value, sizeof(self->value), self->atom_Int, LV2_STATE_IS_POD | LV2_STATE_IS_PORTABLE);
}

static LV2_State_Status restore(LV2_Handle h, LV2_State_Retrieve_Function retrieve, LV2_State_Handle handle, uint32_t flags, const LV2_Feature* const* features)
{
    (void)flags; (void)features;
    Plugin* self = h;
    size_t size;
    uint32_t type, valflags;
    const void* value = retrieve(handle, self->key, &size, &type, &valflags);
    if (!value || size != sizeof(self->value))
        return LV2_STATE_ERR_NO_PROPERTY;
    self->schedule->schedule_work(self->schedule->handle, size, value);
    return LV2_STATE_SUCCESS;
}

static const void* extension_data(const char* uri)
{
    static const LV2_Worker_Interface worker = { work, work_response, NULL };
    static const LV2_State_Interface state = { save, restore };
    if (!strcmp(uri, LV2_WORKER__interface)) return &worker;
    if (!strcmp(uri, LV2_STATE__interface)) return &state;
    return NULL;
}

static const LV2_Descriptor descriptor = { "urn:test:worker-state", instantiate, connect_port, NULL, run, NULL, free, extension_data };

LV2_SYMBOL_EXPORT const LV2_Descriptor* lv2_descriptor(uint32_t index) { return index ? NULL : &descriptor; }
