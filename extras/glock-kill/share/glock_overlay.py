#!/usr/bin/env python3
"""GTK4 Layer-Shell interactive AWP sniper scope & SIGKILL overlay daemon."""

from __future__ import annotations

import os
import sys

_LAYER_LIB = "/usr/lib/libgtk4-layer-shell.so"
if os.path.exists(_LAYER_LIB) and "libgtk4-layer-shell" not in os.environ.get("LD_PRELOAD", ""):
    env = os.environ.copy()
    prev = env.get("LD_PRELOAD", "")
    env["LD_PRELOAD"] = f"{_LAYER_LIB}:{prev}" if prev else _LAYER_LIB
    os.execvpe(sys.executable, [sys.executable, *sys.argv], env)

import argparse
import ctypes
import getpass
import json
import math
import random
import signal
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gsk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, Graphene, Gsk, Gtk, Gtk4LayerShell

from assets import ASSET_DIR, generate_sprites, render_killfeed_banner

SOCK_PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "glock-kill.sock")
SOUND_AWP_SHOT = ASSET_DIR / "sounds" / "awp_combo.wav"
SOUND_AWP_ZOOM = ASSET_DIR / "sounds" / "awp_zoom_crisp.wav"

# AWP viewmodel sprite geometry constants (860x580)
AWP_W, AWP_H = 860.0, 580.0
PIVOT_X, PIVOT_Y = 620.0, 395.0
MUZZLE_X, MUZZLE_Y = 38.0, 86.0
EJECT_X, EJECT_Y = 420.0, 204.0
BASE_BARREL_ANGLE = math.atan2(MUZZLE_Y - 195.0, MUZZLE_X - 420.0)

SCOPE_SIZE = 640.0
SCOPE_HALF = 320.0

PROTECTED_COMMS = {"Hyprland", "Xwayland", "systemd", "dbus-daemon", "pipewire", "wireplumber"}


class _CairoRect(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("width", ctypes.c_int),
        ("height", ctypes.c_int),
    ]


def _setup_cairo_gdk_helpers():
    libcairo = ctypes.CDLL("libcairo.so.2")
    libgtk = ctypes.CDLL("libgtk-4.so.1")
    libcairo.cairo_region_create.restype = ctypes.c_void_p
    libcairo.cairo_region_create_rectangle.argtypes = [ctypes.POINTER(_CairoRect)]
    libcairo.cairo_region_create_rectangle.restype = ctypes.c_void_p
    libcairo.cairo_region_destroy.argtypes = [ctypes.c_void_p]
    libgtk.gdk_surface_set_input_region.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    ctypes.pythonapi.PyCapsule_GetPointer.restype = ctypes.c_void_p
    ctypes.pythonapi.PyCapsule_GetPointer.argtypes = [ctypes.py_object, ctypes.c_char_p]
    return libcairo, libgtk


_LIBCAIRO, _LIBGTK = _setup_cairo_gdk_helpers()


def set_surface_click_through(surface: Gdk.Surface | None, click_through: bool,
                              w: int = 1920, h: int = 1080) -> None:
    if surface is None:
        return
    surf_ptr = ctypes.pythonapi.PyCapsule_GetPointer(surface.__gpointer__, None)
    if click_through:
        region = _LIBCAIRO.cairo_region_create()
    else:
        rect = _CairoRect(0, 0, max(1, w), max(1, h))
        region = _LIBCAIRO.cairo_region_create_rectangle(ctypes.byref(rect))
    _LIBGTK.gdk_surface_set_input_region(surf_ptr, region)
    _LIBCAIRO.cairo_region_destroy(region)


def pil_to_texture(pil_img) -> Gdk.MemoryTexture:
    rgba = pil_img.convert("RGBA")
    data = rgba.tobytes()
    gbytes = GLib.Bytes.new(data)
    return Gdk.MemoryTexture.new(
        rgba.width, rgba.height, Gdk.MemoryFormat.R8G8B8A8, gbytes, rgba.width * 4
    )


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def ease_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def transform_centered(cx: float, cy: float, w: float, h: float,
                       angle_deg: float = 0.0, sx: float = 1.0, sy: float = 1.0) -> Gsk.Transform:
    tr = Gsk.Transform.new()
    p = Graphene.Point()
    p.x, p.y = float(cx), float(cy)
    tr = tr.translate(p)
    if angle_deg:
        tr = tr.rotate(float(angle_deg))
    if sx != 1.0 or sy != 1.0:
        tr = tr.scale(float(sx), float(sy))
    p2 = Graphene.Point()
    p2.x, p2.y = float(-w * 0.5), float(-h * 0.5)
    return tr.translate(p2)


def transform_awp(anchor_x: float, anchor_y: float, angle_deg: float, scale: float = 1.0) -> Gsk.Transform:
    tr = Gsk.Transform.new()
    p = Graphene.Point()
    p.x, p.y = float(anchor_x), float(anchor_y)
    tr = tr.translate(p)
    if angle_deg:
        tr = tr.rotate(float(angle_deg))
    if scale != 1.0:
        tr = tr.scale(float(scale), float(scale))
    p2 = Graphene.Point()
    p2.x, p2.y = -PIVOT_X, -PIVOT_Y
    return tr.translate(p2)


def sprite_point_to_screen(anchor_x: float, anchor_y: float, angle_deg: float,
                           scale: float, sx: float, sy: float) -> tuple[float, float]:
    dx = (sx - PIVOT_X) * scale
    dy = (sy - PIVOT_Y) * scale
    rad = math.radians(angle_deg)
    rx = dx * math.cos(rad) - dy * math.sin(rad)
    ry = dx * math.sin(rad) + dy * math.cos(rad)
    return anchor_x + rx, anchor_y + ry


def make_picture(tex: Gdk.Texture, fixed: Gtk.Fixed) -> Gtk.Picture:
    pic = Gtk.Picture.new_for_paintable(tex)
    pic.set_can_shrink(False)
    pic.set_can_target(False)
    pic.set_size_request(tex.get_width(), tex.get_height())
    pic.set_visible(False)
    fixed.put(pic, 0.0, 0.0)
    return pic


@dataclass
class ShotInstance:
    start_t: float
    address: str
    pid: int
    tx: float
    ty: float
    mon_w: float
    mon_h: float
    app_name: str
    aim_angle_deg: float
    anchor_rest_x: float
    anchor_rest_y: float
    gun_scale: float
    muzzle_rot: float
    fired: bool = False
    killed_win: bool = False
    hole_pic: Gtk.Picture | None = None
    hit_pic: Gtk.Picture | None = None
    tracer_pic: Gtk.Picture | None = None
    muzzle_pic: Gtk.Picture | None = None
    aura_pic: Gtk.Picture | None = None
    casing_pic: Gtk.Picture | None = None
    smoke_pics: list[Gtk.Picture] = field(default_factory=list)
    smoke_seeds: list[tuple[float, float, float, float]] = field(default_factory=list)
    kf_pic: Gtk.Picture | None = None
    kf_w: float = 0.0
    kf_h: float = 0.0
    kf_slot: int = 0
    casing_vx: float = 280.0
    casing_vy: float = -540.0
    casing_spin: float = 860.0
    casing_x0: float = 0.0
    casing_y0: float = 0.0

    def destroy_widgets(self, fixed: Gtk.Fixed) -> None:
        for w in [
            self.hole_pic,
            self.hit_pic,
            self.tracer_pic,
            self.muzzle_pic,
            self.aura_pic,
            self.casing_pic,
            self.kf_pic,
            *self.smoke_pics,
        ]:
            if w is not None:
                fixed.remove(w)


class AwpOverlayApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="dev.strkz.glockkill")
        self.win: Gtk.Window | None = None
        self.fixed: Gtk.Fixed | None = None
        self.textures: dict[str, Gdk.Texture] = {}
        self.awp_pic: Gtk.Picture | None = None

        # Aiming / Scope UI widgets
        self.aiming: bool = False
        self.aim_start_t: float = 0.0
        self.aim_x: float = 960.0
        self.aim_y: float = 540.0
        self.mon_x: float = 0.0
        self.mon_y: float = 0.0
        self.mon_w: float = 1920.0
        self.mon_h: float = 1080.0
        self.candidates: list[dict] = []
        self.last_hover_addr: str | None = "__unset__"
        self.blank_cursor: Gdk.Cursor | None = None

        self.curtains: list[Gtk.Box] = []
        self.scope_ring_pic: Gtk.Picture | None = None
        self.target_box: Gtk.Box | None = None
        self.hud_label: Gtk.Label | None = None
        self.hint_label: Gtk.Label | None = None

        self.shots: list[ShotInstance] = []
        self.tick_id: int = 0
        self.last_gun_shot_t: float = -10.0
        self.last_aim_angle: float = 0.0
        self.last_anchor_x: float = 1520.0
        self.last_anchor_y: float = 980.0
        self.last_gun_scale: float = 1.0
        self.username: str = getpass.getuser()
        self.sock_server: socket.socket | None = None

    def do_activate(self) -> None:
        if self.win is not None:
            return

        paths = generate_sprites(force=False)
        for k, p in paths.items():
            self.textures[k] = Gdk.Texture.new_from_filename(str(p))

        css = Gtk.CssProvider()
        css.load_from_data(b"""
            window, fixed, picture {
                background: transparent;
                background-color: transparent;
            }
            .scope-curtain {
                background-color: rgba(4, 6, 12, 0.878);
            }
            .target-box {
                border: 2px dashed rgba(255, 65, 85, 0.92);
                border-radius: 12px;
                background-color: rgba(255, 35, 55, 0.06);
            }
            .hud-pill {
                background-color: rgba(12, 14, 22, 0.92);
                color: #9be7ff;
                border: 2px solid rgba(0, 220, 255, 0.75);
                border-radius: 10px;
                padding: 7px 14px;
                font-family: "JetBrainsMono Nerd Font", monospace;
                font-weight: 800;
                font-size: 14px;
            }
            .hud-pill-locked {
                background-color: rgba(24, 10, 14, 0.94);
                color: #ffde59;
                border: 2px solid rgba(255, 65, 85, 0.95);
                border-radius: 10px;
                padding: 7px 14px;
                font-family: "JetBrainsMono Nerd Font", monospace;
                font-weight: 800;
                font-size: 14px;
            }
            .hint-pill {
                background-color: rgba(10, 12, 18, 0.85);
                color: rgba(220, 232, 248, 0.92);
                border: 1px solid rgba(120, 145, 180, 0.45);
                border-radius: 8px;
                padding: 5px 12px;
                font-family: "JetBrainsMono Nerd Font", monospace;
                font-weight: 700;
                font-size: 12px;
            }
        """)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.blank_cursor = Gdk.Cursor.new_from_name("none", None)

        win = Gtk.Window(application=self)
        win.set_decorated(False)
        win.set_can_focus(False)
        win.set_focusable(False)
        win.set_can_target(True)

        Gtk4LayerShell.init_for_window(win)
        Gtk4LayerShell.set_namespace(win, "glock-kill")
        Gtk4LayerShell.set_layer(win, Gtk4LayerShell.Layer.OVERLAY)
        Gtk4LayerShell.set_keyboard_mode(win, Gtk4LayerShell.KeyboardMode.NONE)
        Gtk4LayerShell.set_exclusive_zone(win, -1)
        for edge in (
            Gtk4LayerShell.Edge.TOP,
            Gtk4LayerShell.Edge.BOTTOM,
            Gtk4LayerShell.Edge.LEFT,
            Gtk4LayerShell.Edge.RIGHT,
        ):
            Gtk4LayerShell.set_anchor(win, edge, True)

        overlay = Gtk.Overlay()
        spacer = Gtk.Box()
        spacer.set_can_target(False)
        overlay.set_child(spacer)

        fixed = Gtk.Fixed()
        fixed.set_overflow(Gtk.Overflow.HIDDEN)
        overlay.add_overlay(fixed)
        overlay.set_clip_overlay(fixed, True)
        win.set_child(overlay)

        # Target outline box (behind curtains/scope)
        tbox = Gtk.Box()
        tbox.add_css_class("target-box")
        tbox.set_can_target(False)
        tbox.set_visible(False)
        fixed.put(tbox, 0.0, 0.0)
        self.target_box = tbox

        # Scope ring + 4 dark surrounding curtains
        self.scope_ring_pic = make_picture(self.textures["scope_ring"], fixed)
        for _ in range(4):
            c = Gtk.Box()
            c.add_css_class("scope-curtain")
            c.set_can_target(False)
            c.set_visible(False)
            fixed.put(c, 0.0, 0.0)
            self.curtains.append(c)

        # HUD & controls hint
        hud = Gtk.Label(label="")
        hud.add_css_class("hud-pill")
        hud.set_can_target(False)
        hud.set_visible(False)
        fixed.put(hud, 0.0, 0.0)
        self.hud_label = hud

        hint = Gtk.Label(label="AWP-KILL  •  ЛКМ: ВЫСТРЕЛ (KILL -9)  •  ПКМ / ESC: ОТМЕНА")
        hint.add_css_class("hint-pill")
        hint.set_can_target(False)
        hint.set_visible(False)
        fixed.put(hint, 0.0, 0.0)
        self.hint_label = hint

        # Persistent AWP viewmodel
        self.awp_pic = make_picture(self.textures["awp"], fixed)

        # Input controllers for aiming
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_motion)
        motion.connect("enter", self._on_motion)
        win.add_controller(motion)

        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", self._on_mouse_pressed)
        win.add_controller(click)

        key = Gtk.EventControllerKey()
        key.connect("key-pressed", self._on_key_pressed)
        win.add_controller(key)

        win.connect("realize", lambda w: self._sync_input_mode())
        win.connect("map", lambda w: self._sync_input_mode())

        self.win = win
        self.fixed = fixed
        self.hold()
        self._start_socket_server()

    def _sync_input_mode(self) -> None:
        if self.win is None:
            return
        surf = self.win.get_surface()
        if self.aiming:
            Gtk4LayerShell.set_keyboard_mode(self.win, Gtk4LayerShell.KeyboardMode.EXCLUSIVE)
            self.win.set_can_focus(True)
            self.win.set_focusable(True)
            self.win.set_cursor(self.blank_cursor)
            set_surface_click_through(surf, False, int(self.mon_w), int(self.mon_h))
        else:
            Gtk4LayerShell.set_keyboard_mode(self.win, Gtk4LayerShell.KeyboardMode.NONE)
            self.win.set_can_focus(False)
            self.win.set_focusable(False)
            self.win.set_cursor(None)
            set_surface_click_through(surf, True)

    def _start_socket_server(self) -> None:
        if os.path.exists(SOCK_PATH):
            try:
                os.unlink(SOCK_PATH)
            except OSError:
                pass
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(SOCK_PATH)
        srv.listen(16)
        srv.setblocking(False)
        self.sock_server = srv
        GLib.io_add_watch(srv.fileno(), GLib.IO_IN, self._on_socket_accept)

    def _on_socket_accept(self, _fd: int, _cond: GLib.IOCondition) -> bool:
        assert self.sock_server is not None
        while True:
            try:
                conn, _ = self.sock_server.accept()
            except BlockingIOError:
                break
            try:
                conn.settimeout(0.25)
                chunks = []
                while True:
                    chunk = conn.recv(8192)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    if b"\n" in chunk:
                        break
                conn.close()
                raw = b"".join(chunks).decode("utf-8", "ignore")
                for line in raw.splitlines():
                    line = line.strip()
                    if line:
                        payload = json.loads(line)
                        action = payload.get("action", "aim")
                        if action == "aim":
                            self.start_aiming(payload)
                        else:
                            self.trigger_shot_direct(payload)
            except Exception as exc:
                print(f"[glock-kill] socket payload error: {exc}", file=sys.stderr)
        return True

    def _match_monitor(self, mon_x: float, mon_y: float) -> Gdk.Monitor | None:
        disp = Gdk.Display.get_default()
        if disp is None:
            return None
        monitors = disp.get_monitors()
        for i in range(monitors.get_n_items()):
            mon = monitors.get_item(i)
            geom = mon.get_geometry()
            if geom.x == int(mon_x) and geom.y == int(mon_y):
                return mon
        return monitors.get_item(0) if monitors.get_n_items() > 0 else None

    def _play_sound(self, path: Path) -> None:
        if not path.exists():
            return
        for player in ("pw-play", "paplay"):
            if subprocess.run(["which", player], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                subprocess.Popen(
                    [player, str(path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return

    def _kill_target_window(self, pid: int, address: str) -> None:
        killed = False
        if pid > 1 and pid != os.getpid():
            comm = ""
            try:
                comm = Path(f"/proc/{pid}/comm").read_text(encoding="utf-8", errors="ignore").strip()
            except OSError:
                comm = ""
            if comm not in PROTECTED_COMMS:
                try:
                    os.kill(pid, signal.SIGKILL)
                    killed = True
                except OSError:
                    killed = False

        if not killed and address:
            subprocess.Popen(
                ["hyprctl", "dispatch", "closewindow", f"address:{address}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

    def _hit_test(self, x: float, y: float) -> dict | None:
        gx = x + self.mon_x
        gy = y + self.mon_y
        for c in self.candidates:
            wx, wy, ww, wh = c["wx"], c["wy"], c["ww"], c["wh"]
            if wx <= gx <= wx + ww and wy <= gy <= wy + wh:
                return c
        return None

    def start_aiming(self, payload: dict) -> None:
        assert self.win is not None

        # Pressing Alt+F4 again while aiming cancels scope mode cleanly
        if self.aiming:
            self._stop_aiming(hide_if_idle=True)
            return

        self.mon_x = float(payload.get("mon_x", 0))
        self.mon_y = float(payload.get("mon_y", 0))
        self.mon_w = float(payload.get("mon_w", 1920))
        self.mon_h = float(payload.get("mon_h", 1080))
        self.aim_x = clamp(float(payload.get("cx", self.mon_w * 0.5)), 0.0, self.mon_w)
        self.aim_y = clamp(float(payload.get("cy", self.mon_h * 0.5)), 0.0, self.mon_h)
        self.candidates = list(payload.get("windows") or [])
        self.last_hover_addr = "__unset__"
        self.aim_start_t = time.monotonic()
        self.aiming = True

        if not self.shots:
            gdk_mon = self._match_monitor(self.mon_x, self.mon_y)
            if gdk_mon is not None:
                Gtk4LayerShell.set_monitor(self.win, gdk_mon)
            self.win.set_default_size(int(self.mon_w), int(self.mon_h))

        self._play_sound(SOUND_AWP_ZOOM)

        if not self.win.get_visible():
            self.win.set_visible(True)
            self.win.present()
        self._sync_input_mode()
        self.win.grab_focus()

        self._update_scope_layout()
        if self.tick_id == 0:
            self.tick_id = self.win.add_tick_callback(self._on_tick)

    def _stop_aiming(self, hide_if_idle: bool = True) -> None:
        assert self.win is not None
        self.aiming = False
        if self.scope_ring_pic is not None:
            self.scope_ring_pic.set_visible(False)
        for c in self.curtains:
            c.set_visible(False)
        if self.target_box is not None:
            self.target_box.set_visible(False)
        if self.hud_label is not None:
            self.hud_label.set_visible(False)
        if self.hint_label is not None:
            self.hint_label.set_visible(False)
        self._sync_input_mode()
        if hide_if_idle and not self.shots and (time.monotonic() - self.last_gun_shot_t) >= 0.62:
            self.win.set_visible(False)

    def _on_motion(self, _ctrl: Gtk.EventControllerMotion, x: float, y: float, *_rest) -> None:
        if not self.aiming:
            return
        self.aim_x = clamp(x, 0.0, self.mon_w)
        self.aim_y = clamp(y, 0.0, self.mon_h)
        self._update_scope_layout()

    def _on_key_pressed(self, _ctrl: Gtk.EventControllerKey, keyval: int,
                        _keycode: int, _state: Gdk.ModifierType) -> bool:
        if not self.aiming:
            return False
        if keyval in (Gdk.KEY_Escape, Gdk.KEY_q, Gdk.KEY_Q):
            self._stop_aiming(hide_if_idle=True)
            return True
        return False

    def _on_mouse_pressed(self, gesture: Gtk.GestureClick, _n_press: int, x: float, y: float) -> None:
        if not self.aiming:
            return
        btn = gesture.get_current_button()
        if btn == 3:
            self._stop_aiming(hide_if_idle=True)
            return
        if btn == 1:
            self.aim_x = clamp(x, 0.0, self.mon_w)
            self.aim_y = clamp(y, 0.0, self.mon_h)
            target = self._hit_test(self.aim_x, self.aim_y)
            self._stop_aiming(hide_if_idle=False)
            self._fire_awp_at(self.aim_x, self.aim_y, target)

    def _update_scope_layout(self) -> None:
        assert self.fixed is not None
        if not self.aiming:
            return

        ax = round(self.aim_x)
        ay = round(self.aim_y)
        mw = int(self.mon_w)
        mh = int(self.mon_h)

        # Quick-scope snap-in scale over first 70ms
        st = time.monotonic() - self.aim_start_t
        zoom_p = ease_out_cubic(min(1.0, st / 0.07))
        scope_scale = 1.18 - 0.18 * zoom_p

        if self.scope_ring_pic is not None:
            self.scope_ring_pic.set_visible(True)
            self.scope_ring_pic.set_opacity(zoom_p)
            self.fixed.set_child_transform(
                self.scope_ring_pic,
                transform_centered(float(ax), float(ay), SCOPE_SIZE, SCOPE_SIZE, 0.0, scope_scale, scope_scale),
            )

        # 4 surrounding curtains aligned to scope ring square edges
        half = int(SCOPE_HALF * scope_scale)
        sx0 = ax - half
        sy0 = ay - half
        sx1 = ax + half
        sy1 = ay + half
        rects = [
            (0, 0, mw, max(0, sy0)),                                              # top
            (0, sy1, mw, max(0, mh - sy1)),                                       # bottom
            (0, max(0, sy0), max(0, sx0), max(0, min(mh, sy1) - max(0, sy0))),    # left
            (sx1, max(0, sy0), max(0, mw - sx1), max(0, min(mh, sy1) - max(0, sy0))),  # right
        ]
        for box, (rx, ry, rw, rh) in zip(self.curtains, rects):
            if rw > 0 and rh > 0:
                box.set_visible(True)
                box.set_opacity(zoom_p)
                box.set_size_request(rw, rh)
                self.fixed.move(box, float(rx), float(ry))
            else:
                box.set_visible(False)

        # Target lock detection & bounding box
        target = self._hit_test(self.aim_x, self.aim_y)
        cur_addr = target["address"] if target else None
        if cur_addr != self.last_hover_addr:
            self.last_hover_addr = cur_addr
            if self.hud_label is not None:
                if target:
                    name = (target.get("app") or "Window").strip()
                    if len(name) > 26:
                        name = name[:24] + "…"
                    self.hud_label.set_text(f"LOCKED: {name}  •  PID {target['pid']}  •  KILL -9")
                    self.hud_label.remove_css_class("hud-pill")
                    self.hud_label.add_css_class("hud-pill-locked")
                else:
                    self.hud_label.set_text("NO TARGET  •  Наведи прицел на окно")
                    self.hud_label.remove_css_class("hud-pill-locked")
                    self.hud_label.add_css_class("hud-pill")

        if self.target_box is not None:
            if target:
                tx = max(0, int(target["wx"] - self.mon_x))
                ty = max(0, int(target["wy"] - self.mon_y))
                tw = max(10, int(target["ww"]))
                th = max(10, int(target["wh"]))
                self.target_box.set_visible(True)
                self.target_box.set_size_request(tw, th)
                self.fixed.move(self.target_box, float(tx), float(ty))
            else:
                self.target_box.set_visible(False)

        if self.hud_label is not None:
            self.hud_label.set_visible(True)
            nat = self.hud_label.get_preferred_size()[1]
            hw = max(240, nat.width)
            hx = clamp(ax - hw * 0.5, 16.0, max(16.0, mw - hw - 16.0))
            hy = ay + 305.0 if (ay + 355.0) < mh else max(24.0, ay - 350.0)
            self.fixed.move(self.hud_label, hx, hy)

        if self.hint_label is not None:
            self.hint_label.set_visible(True)
            nat_h = self.hint_label.get_preferred_size()[1]
            hhw = max(360, nat_h.width)
            self.fixed.move(self.hint_label, (mw - hhw) * 0.5, mh - 46.0)

    def trigger_shot_direct(self, payload: dict) -> None:
        self.mon_x = float(payload.get("mon_x", 0))
        self.mon_y = float(payload.get("mon_y", 0))
        self.mon_w = float(payload.get("mon_w", 1920))
        self.mon_h = float(payload.get("mon_h", 1080))
        tx = clamp(float(payload.get("wx", 400)) - self.mon_x + float(payload.get("ww", 800)) * 0.5, 80.0, self.mon_w - 80.0)
        ty = clamp(float(payload.get("wy", 200)) - self.mon_y + float(payload.get("wh", 600)) * 0.45, 80.0, self.mon_h - 80.0)
        target = {
            "address": payload.get("address", ""),
            "pid": int(payload.get("pid", 0)),
            "app": payload.get("app", "Window"),
        }
        self._fire_awp_at(tx, ty, target)

    def _fire_awp_at(self, tx: float, ty: float, target: dict | None) -> None:
        assert self.win is not None and self.fixed is not None

        mon_w, mon_h = self.mon_w, self.mon_h
        address = str(target.get("address", "")) if target else ""
        pid = int(target.get("pid", 0)) if target else 0
        app_name = str(target.get("app", "")) if target else ""

        gun_scale = clamp(mon_h / 1080.0, 0.75, 1.35)
        anchor_rest_x = mon_w * 0.78 + (tx / mon_w) * (mon_w * 0.12)
        anchor_rest_y = mon_h - 15.0 * gun_scale

        desired_angle = math.atan2(
            ty - (anchor_rest_y - 240.0 * gun_scale),
            tx - (anchor_rest_x - 360.0 * gun_scale),
        )
        aim_angle_deg = clamp(math.degrees(desired_angle - BASE_BARREL_ANGLE), -22.0, 18.0)

        now = time.monotonic()
        kf_slot = len([s for s in self.shots if (now - s.start_t) < 1.25]) % 5

        shot = ShotInstance(
            start_t=now,
            address=address,
            pid=pid,
            tx=tx,
            ty=ty,
            mon_w=mon_w,
            mon_h=mon_h,
            app_name=app_name,
            aim_angle_deg=aim_angle_deg,
            anchor_rest_x=anchor_rest_x,
            anchor_rest_y=anchor_rest_y,
            gun_scale=gun_scale,
            muzzle_rot=random.uniform(-25.0, 25.0),
            kf_slot=kf_slot,
            casing_vx=random.uniform(220.0, 350.0),
            casing_vy=random.uniform(-640.0, -490.0),
            casing_spin=random.uniform(680.0, 980.0),
        )

        shot.hole_pic = make_picture(self.textures["hole"], self.fixed)
        shot.tracer_pic = make_picture(self.textures["tracer"], self.fixed)
        shot.hit_pic = make_picture(self.textures["hitmarker"], self.fixed)
        shot.muzzle_pic = make_picture(self.textures["muzzle"], self.fixed)
        shot.casing_pic = make_picture(self.textures["casing"], self.fixed)
        if target is not None:
            shot.aura_pic = make_picture(self.textures["aura"], self.fixed)
            kf_img = render_killfeed_banner(app_name, self.username, is_kill=True)
            shot.kf_w = float(kf_img.width)
            shot.kf_h = float(kf_img.height)
            shot.kf_pic = make_picture(pil_to_texture(kf_img), self.fixed)

        for _ in range(3):
            shot.smoke_pics.append(make_picture(self.textures["smoke"], self.fixed))
            shot.smoke_seeds.append((
                random.uniform(-24.0, 24.0),
                random.uniform(-16.0, 16.0),
                random.uniform(0.60, 1.10),
                random.uniform(0.0, 1.0),
            ))

        # Keep AWP viewmodel on top of bullet holes / flashes / smoke
        assert self.awp_pic is not None
        self.fixed.remove(self.awp_pic)
        self.fixed.put(self.awp_pic, 0.0, 0.0)

        self.shots.append(shot)
        self.last_gun_shot_t = now
        self.last_aim_angle = aim_angle_deg
        self.last_anchor_x = anchor_rest_x
        self.last_anchor_y = anchor_rest_y
        self.last_gun_scale = gun_scale

        self._play_sound(SOUND_AWP_SHOT)

        if not self.win.get_visible():
            self.win.set_visible(True)
            self.win.present()
        self._sync_input_mode()

        self._on_tick(self.win, None)
        if self.tick_id == 0:
            self.tick_id = self.win.add_tick_callback(self._on_tick)

    def _on_tick(self, _widget: Gtk.Widget, _frame_clock: Gdk.FrameClock | None) -> bool:
        assert self.win is not None and self.fixed is not None and self.awp_pic is not None

        now = time.monotonic()
        if self.aiming and (now - self.aim_start_t) < 0.09:
            self._update_scope_layout()

        t_kill = 0.085
        total_life = 1.25

        # --- 1. Animate AWP Viewmodel Kick + Lower ---
        gt = now - self.last_gun_shot_t
        if gt < 0.62:
            if gt < 0.34:
                # Immediate heavy sniper recoil kickback + spring settle
                if gt < 0.045:
                    k = ease_out_cubic(gt / 0.045)
                else:
                    k = max(0.0, 1.0 - ease_out_cubic((gt - 0.045) / 0.295))
                dx = k * 54.0
                dy = k * 36.0
                recoil_deg = k * 23.0
                gun_alpha = 1.0
            else:
                lt = (gt - 0.34) / 0.28
                p = ease_out_cubic(lt)
                dx = p * 140.0
                dy = p * 310.0
                recoil_deg = -p * 12.0
                gun_alpha = clamp(1.0 - (lt - 0.40) / 0.60, 0.0, 1.0)

            cur_angle = self.last_aim_angle + recoil_deg
            cur_ax = self.last_anchor_x + dx
            cur_ay = self.last_anchor_y + dy

            self.awp_pic.set_visible(True)
            self.awp_pic.set_opacity(gun_alpha)
            self.fixed.set_child_transform(
                self.awp_pic,
                transform_awp(cur_ax, cur_ay, cur_angle, self.last_gun_scale),
            )
        else:
            cur_angle = self.last_aim_angle
            cur_ax = self.last_anchor_x
            cur_ay = self.last_anchor_y
            self.awp_pic.set_visible(False)

        # --- 2. Animate active shot FX & SIGKILL ---
        alive: list[ShotInstance] = []
        for s in self.shots:
            st = now - s.start_t
            if st >= total_life:
                s.destroy_widgets(self.fixed)
                continue

            if not s.fired:
                s.fired = True
                s.casing_x0, s.casing_y0 = sprite_point_to_screen(
                    cur_ax, cur_ay, cur_angle, s.gun_scale, EJECT_X, EJECT_Y
                )

            if st >= t_kill and not s.killed_win:
                s.killed_win = True
                if s.pid > 0 or s.address:
                    self._kill_target_window(s.pid, s.address)

            mx, my = sprite_point_to_screen(
                cur_ax, cur_ay, cur_angle, s.gun_scale, MUZZLE_X, MUZZLE_Y
            )

            # Muzzle Flash (0 -> 0.095s)
            if s.muzzle_pic is not None:
                if st < 0.095:
                    fp = st / 0.095
                    ms = (0.85 + 0.55 * ease_out_cubic(fp)) * s.gun_scale
                    s.muzzle_pic.set_visible(True)
                    s.muzzle_pic.set_opacity(1.0 - fp ** 1.6)
                    self.fixed.set_child_transform(
                        s.muzzle_pic,
                        transform_centered(mx, my, 380.0, 380.0, s.muzzle_rot, ms, ms),
                    )
                else:
                    s.muzzle_pic.set_visible(False)

            # Sniper Tracer (0 -> 0.075s)
            if s.tracer_pic is not None:
                if st < 0.075:
                    tp = st / 0.075
                    dx_t = s.tx - mx
                    dy_t = s.ty - my
                    dist = max(20.0, math.hypot(dx_t, dy_t))
                    ang = math.degrees(math.atan2(dy_t, dx_t))
                    mid_x = (mx + s.tx) * 0.5
                    mid_y = (my + s.ty) * 0.5
                    s.tracer_pic.set_visible(True)
                    s.tracer_pic.set_opacity(1.0 - tp)
                    self.fixed.set_child_transform(
                        s.tracer_pic,
                        transform_centered(mid_x, mid_y, 512.0, 28.0, ang, dist / 512.0, 1.25 - 0.5 * tp),
                    )
                else:
                    s.tracer_pic.set_visible(False)

            # Bullet Hole + Shattered Glass (0 -> 0.34s)
            if s.hole_pic is not None:
                if st < 0.34:
                    hs = 0.85 + 0.15 * ease_out_cubic(min(1.0, st / 0.04))
                    alpha = 1.0 if st < 0.14 else clamp(1.0 - (st - 0.14) / 0.20, 0.0, 1.0)
                    s.hole_pic.set_visible(True)
                    s.hole_pic.set_opacity(alpha)
                    self.fixed.set_child_transform(
                        s.hole_pic,
                        transform_centered(s.tx, s.ty, 420.0, 420.0, 0.0, hs, hs),
                    )
                else:
                    s.hole_pic.set_visible(False)

            # MLG Hitmarker (0 -> 0.28s)
            if s.hit_pic is not None:
                if st < 0.28:
                    hscale = 1.50 - 0.50 * ease_out_cubic(min(1.0, st / 0.08))
                    halpha = 1.0 if st < 0.14 else clamp(1.0 - (st - 0.14) / 0.14, 0.0, 1.0)
                    s.hit_pic.set_visible(True)
                    s.hit_pic.set_opacity(halpha)
                    self.fixed.set_child_transform(
                        s.hit_pic,
                        transform_centered(s.tx, s.ty, 170.0, 170.0, 0.0, hscale, hscale),
                    )
                else:
                    s.hit_pic.set_visible(False)

            # .338 Brass Shell Casing (0 -> 0.82s)
            if s.casing_pic is not None:
                if st < 0.82:
                    g = 1850.0
                    cx = s.casing_x0 + s.casing_vx * st
                    cy = s.casing_y0 + s.casing_vy * st + 0.5 * g * (st ** 2)
                    crot = s.casing_spin * st
                    calpha = 1.0 if st < 0.62 else clamp(1.0 - (st - 0.62) / 0.20, 0.0, 1.0)
                    s.casing_pic.set_visible(True)
                    s.casing_pic.set_opacity(calpha)
                    self.fixed.set_child_transform(
                        s.casing_pic,
                        transform_centered(cx, cy, 84.0, 32.0, crot, s.gun_scale, s.gun_scale),
                    )
                else:
                    s.casing_pic.set_visible(False)

            # Gunpowder Smoke Puffs
            for idx, sm_pic in enumerate(s.smoke_pics):
                ox, oy, base_sc, delay = s.smoke_seeds[idx]
                smt = st - delay * 0.06
                if 0.0 <= smt < 0.86:
                    sp = smt / 0.86
                    bx, by = (s.tx, s.ty) if idx < 2 else (mx, my)
                    sx_p = bx + ox * (0.6 + sp * 1.4)
                    sy_p = by + oy - sp * 100.0
                    sc = (base_sc + sp * 0.95) * s.gun_scale
                    salpha = (1.0 - sp) * 0.55 * min(1.0, smt / 0.08)
                    sm_pic.set_visible(True)
                    sm_pic.set_opacity(salpha)
                    self.fixed.set_child_transform(
                        sm_pic,
                        transform_centered(sx_p, sy_p, 160.0, 160.0, sp * 35.0, sc, sc),
                    )
                else:
                    sm_pic.set_visible(False)

            # "+10000 AURA" Floating Popup
            if s.aura_pic is not None:
                at = st - 0.01
                if 0.0 <= at < 0.95:
                    ap = at / 0.95
                    asc = ease_out_back(min(1.0, at / 0.16)) * 0.95
                    ay = (s.ty - 64.0) - ease_out_cubic(ap) * 85.0
                    aalpha = 1.0 if ap < 0.65 else clamp(1.0 - (ap - 0.65) / 0.35, 0.0, 1.0)
                    s.aura_pic.set_visible(True)
                    s.aura_pic.set_opacity(aalpha)
                    self.fixed.set_child_transform(
                        s.aura_pic,
                        transform_centered(s.tx, ay, 520.0, 120.0, 0.0, asc, asc),
                    )
                else:
                    s.aura_pic.set_visible(False)

            # CS2 AWP Killfeed Banner
            if s.kf_pic is not None:
                kt = st - 0.015
                if 0.0 <= kt < 1.18:
                    slide_in = ease_out_cubic(min(1.0, kt / 0.12))
                    kalpha = 1.0 if kt < 0.90 else clamp(1.0 - (kt - 0.90) / 0.28, 0.0, 1.0)
                    kx_target = s.mon_w - s.kf_w * 0.5 - 24.0
                    kx = kx_target + (1.0 - slide_in) * 180.0
                    ky = 74.0 + s.kf_slot * (s.kf_h + 10.0)
                    s.kf_pic.set_visible(True)
                    s.kf_pic.set_opacity(kalpha)
                    self.fixed.set_child_transform(
                        s.kf_pic,
                        transform_centered(kx, ky, s.kf_w, s.kf_h, 0.0, 1.0, 1.0),
                    )
                else:
                    s.kf_pic.set_visible(False)

            alive.append(s)

        self.shots = alive
        if not self.aiming and not self.shots and gt >= 0.62:
            self.awp_pic.set_visible(False)
            self.win.set_visible(False)
            self.tick_id = 0
            return False

        return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--daemon", action="store_true", help="Run overlay daemon")
    args = parser.parse_args()

    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = AwpOverlayApp()
    return app.run([])


if __name__ == "__main__":
    raise SystemExit(main())
