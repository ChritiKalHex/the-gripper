// gamepad_controller_2.cpp - SDL3 gamepad -> serial "g" frames for the 5-motor ESP32 firmware (Linux)
// Usage: ./gamepad_controller_2 /dev/ttyACM0     (or /dev/ttyUSB0)
//
// This program has NO motor logic. It only reports what the controller is doing, 50 times a
// second; the ESP32 firmware does all the mapping (triggers, wrist differential, speed levels).
// That means the wireless Bluepad32 path and this PC path behave identically.
#define SDL_MAIN_USE_CALLBACKS 1
#include <SDL3/SDL.h>
#include <SDL3/SDL_main.h>
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <termios.h>
#include <unistd.h>

#define SEND_INTERVAL_MS 20   // firmware stops the motors if frames stop for 300 ms

// Button bits - must match pad.h on the ESP32
enum : unsigned {
  BTN_A = 1 << 0,  BTN_B = 1 << 1,  BTN_X = 1 << 2,  BTN_Y = 1 << 3,
  BTN_LB = 1 << 4, BTN_RB = 1 << 5,
  BTN_DUP = 1 << 6, BTN_DDOWN = 1 << 7, BTN_DLEFT = 1 << 8, BTN_DRIGHT = 1 << 9,
  BTN_START = 1 << 10, BTN_BACK = 1 << 11,
};

static const struct { SDL_GamepadButton sdl; unsigned bit; } BUTTON_MAP[] = {
  { SDL_GAMEPAD_BUTTON_SOUTH, BTN_A },  { SDL_GAMEPAD_BUTTON_EAST, BTN_B },
  { SDL_GAMEPAD_BUTTON_WEST,  BTN_X },  { SDL_GAMEPAD_BUTTON_NORTH, BTN_Y },
  { SDL_GAMEPAD_BUTTON_LEFT_SHOULDER, BTN_LB }, { SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER, BTN_RB },
  { SDL_GAMEPAD_BUTTON_DPAD_UP, BTN_DUP },      { SDL_GAMEPAD_BUTTON_DPAD_DOWN, BTN_DDOWN },
  { SDL_GAMEPAD_BUTTON_DPAD_LEFT, BTN_DLEFT },  { SDL_GAMEPAD_BUTTON_DPAD_RIGHT, BTN_DRIGHT },
  { SDL_GAMEPAD_BUTTON_START, BTN_START },      { SDL_GAMEPAD_BUTTON_BACK, BTN_BACK },
};

// ---- Serial port ----
static int port_open(const char *name) {
  int fd = open(name, O_RDWR | O_NOCTTY | O_NONBLOCK);
  if (fd < 0) return -1;
  struct termios t;
  tcgetattr(fd, &t);
  cfmakeraw(&t);
  cfsetispeed(&t, B115200);
  cfsetospeed(&t, B115200);
  t.c_cflag |= CLOCAL | CREAD;
  tcsetattr(fd, TCSANOW, &t);
  return fd;
}
static int  port_read(int fd, char *buf, int n) { int r = (int)read(fd, buf, n); return r > 0 ? r : 0; }
static void port_write(int fd, const char *s)   { (void)!write(fd, s, strlen(s)); }

typedef struct {
  int port;
  SDL_Gamepad *pad;
  Uint64 ready_at;     // the board resets when the port opens; wait before sending
  Uint64 next_send;
  char line[96];
  int  line_len;
} App;

static void pump_serial(App *a) {   // just echo what the ESP32 says
  char buf[64];
  int n;
  while ((n = port_read(a->port, buf, sizeof buf)) > 0) {
    for (int i = 0; i < n; i++) {
      char c = buf[i];
      if (c == '\n' || c == '\r') {
        if (a->line_len > 0) { a->line[a->line_len] = 0; a->line_len = 0; SDL_Log("<- %s", a->line); }
      } else if (a->line_len < (int)sizeof a->line - 1) {
        a->line[a->line_len++] = c;
      }
    }
  }
}

static void open_first_pad(App *a) {
  if (a->pad) return;
  int count = 0;
  SDL_JoystickID *ids = SDL_GetGamepads(&count);
  if (ids && count > 0) {
    a->pad = SDL_OpenGamepad(ids[0]);
    if (a->pad) SDL_Log("Gamepad: %s", SDL_GetGamepadName(a->pad));
  }
  SDL_free(ids);
}

// SDL axis (-32768..32767) -> -1000..1000.  Sticks: UP is negative, same as Bluepad32.
static int axis1000(SDL_Gamepad *p, SDL_GamepadAxis ax) {
  int v = SDL_GetGamepadAxis(p, ax) * 1000 / 32767;
  return v > 1000 ? 1000 : (v < -1000 ? -1000 : v);
}

SDL_AppResult SDL_AppInit(void **appstate, int argc, char *argv[]) {
  if (argc < 2) { SDL_Log("Usage: %s <serial port>  (e.g. /dev/ttyACM0)", argv[0]); return SDL_APP_FAILURE; }
  SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, "1");
  if (!SDL_Init(SDL_INIT_GAMEPAD)) { SDL_Log("Couldn't initialize SDL: %s", SDL_GetError()); return SDL_APP_FAILURE; }
  App *a = (App *)SDL_calloc(1, sizeof(App));
  if (!a) return SDL_APP_FAILURE;
  a->port = port_open(argv[1]);
  if (a->port < 0) {
    SDL_Log("Couldn't open %s (in use, or missing the dialout group?)", argv[1]);
    return SDL_APP_FAILURE;
  }
  a->ready_at = SDL_GetTicks() + 2000;
  open_first_pad(a);
  *appstate = a;
  return SDL_APP_CONTINUE;
}

SDL_AppResult SDL_AppEvent(void *appstate, SDL_Event *event) {
  App *a = (App *)appstate;
  switch (event->type) {
    case SDL_EVENT_QUIT: return SDL_APP_SUCCESS;
    case SDL_EVENT_GAMEPAD_ADDED: open_first_pad(a); break;
    case SDL_EVENT_GAMEPAD_REMOVED:
      if (a->pad && SDL_GetGamepadID(a->pad) == event->gdevice.which) {
        SDL_CloseGamepad(a->pad);
        a->pad = NULL;
        port_write(a->port, "x\n");          // fail safe (firmware would also time out)
        SDL_Log("Gamepad disconnected");
      }
      break;
  }
  return SDL_APP_CONTINUE;
}

SDL_AppResult SDL_AppIterate(void *appstate) {
  App *a = (App *)appstate;
  pump_serial(a);
  Uint64 now = SDL_GetTicks();
  if (now >= a->ready_at && a->pad && now >= a->next_send) {
    a->next_send = now + SEND_INTERVAL_MS;
    unsigned btn = 0;
    for (const auto &m : BUTTON_MAP)
      if (SDL_GetGamepadButton(a->pad, m.sdl)) btn |= m.bit;
    int lt = SDL_GetGamepadAxis(a->pad, SDL_GAMEPAD_AXIS_LEFT_TRIGGER)  * 1000 / 32767;
    int rt = SDL_GetGamepadAxis(a->pad, SDL_GAMEPAD_AXIS_RIGHT_TRIGGER) * 1000 / 32767;
    char cmd[96];
    SDL_snprintf(cmd, sizeof cmd, "g %d %d %d %d %d %d %u\n",
                 axis1000(a->pad, SDL_GAMEPAD_AXIS_LEFTX),  axis1000(a->pad, SDL_GAMEPAD_AXIS_LEFTY),
                 axis1000(a->pad, SDL_GAMEPAD_AXIS_RIGHTX), axis1000(a->pad, SDL_GAMEPAD_AXIS_RIGHTY),
                 lt, rt, btn);
    port_write(a->port, cmd);
  }
  SDL_Delay(2);
  return SDL_APP_CONTINUE;
}

void SDL_AppQuit(void *appstate, SDL_AppResult result) {
  App *a = (App *)appstate;
  if (a) {
    if (a->port >= 0) { port_write(a->port, "x\n"); close(a->port); }
    if (a->pad) SDL_CloseGamepad(a->pad);
    SDL_free(a);
  }
}