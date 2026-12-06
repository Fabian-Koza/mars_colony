"""Camera rig (spec §7): iso / free / top / third-person / first-person,
switched by keys 1-5. Renderer-side only; no sim access.
"""
import math
from ursina import camera, Vec3, mouse, held_keys


class CameraRig:
    MODES = ("iso", "free", "top", "third", "first")

    def __init__(self, app):
        self.app = app
        self.mode = "iso"
        self.iso_dist = 130.0
        self.iso_yaw = 35.0
        self.follow = 0
        self.free_pitch = -18.0

    def _dragged(self):
        d = getattr(mouse, "dragged", None)
        if d is not None:
            return bool(d)
        try:
            return bool(mouse.pressed("drag"))
        except Exception:
            return bool(mouse.left and (mouse.delta.x or mouse.delta.y))

    def handle_input(self, dt):
        m = self.mode
        if "1" in held_keys: self.set_mode("iso")
        if "2" in held_keys: self.set_mode("free")
        if "3" in held_keys: self.set_mode("top")
        if "4" in held_keys: self.set_mode("third")
        if "5" in held_keys: self.set_mode("first")
        if self.app.agents and "q" in held_keys:
            self.follow = (self.follow + 1) % max(1, len(self.app.agents))
        if self._dragged():
            if m == "iso":
                self.iso_yaw += mouse.delta.x * 0.3
            elif m == "free":
                camera.rotation_y += mouse.delta.x * 0.2
                self.free_pitch = max(-85, min(30, self.free_pitch - mouse.delta.y * 0.2))
                camera.rotation_x = self.free_pitch
        if m == "free":
            speed = (18 if "shift" in held_keys or "shift" else 8) * dt
            camera.forward += camera.forward * mouse.z * 0 
            forward = Vec3(math.sin(math.radians(camera.rotation_y)), 0,
                           math.cos(math.radians(camera.rotation_y)))
            right = Vec3(forward.z, 0, -forward.x)
            if "w" in held_keys: camera.position += forward * speed
            if "s" in held_keys: camera.position -= forward * speed
            if "a" in held_keys: camera.position -= right * speed
            if "d" in held_keys: camera.position += right * speed
            camera.y = max(camera.y + mouse.z * 0.15, 1.5)
        mouse.z = 0

    def set_mode(self, mode):
        self.mode = mode
        camera.rotation_x = 0
        camera.rotation_z = 0
        if mode == "free":
            camera.rotation_x = self.free_pitch

    def update(self):
        if getattr(self, "video_lock", False):
            # headless video owns the camera directly; the interactive
            # modes (esp. rig.iso, which recenters every tick) must not
            # fight it (2026-12-06: iso video frames came out frozen-
            # distance because rig.iso overwrote the scripted cam)
            return
        a = self.app
        ctr = a.colony_center
        if self.mode == "iso":
            self.iso_dist = max(40, min(400, self.iso_dist - mouse.z * 3))
            r = math.radians(self.iso_yaw)
            camera.position = (ctr[0] + math.sin(r) * self.iso_dist * 0.9,
                               self.iso_dist * 0.32,
                               ctr[1] + math.cos(r) * self.iso_dist * 0.9)
            camera.look_at(Vec3(ctr[0], 2, ctr[1]))
            camera.rotation_z = 0
        elif self.mode == "top":
            camera.position = (ctr[0], 150, ctr[1] + 0.001)
            camera.rotation = (90, 0, 0)
        elif self.mode in ("third", "first") and a.agents:
            ag = a.agents[min(self.follow, len(a.agents) - 1)]
            p = ag.root.position
            if self.mode == "third":
                yaw = math.radians(ag.root.rotation_y)
                back = Vec3(-math.sin(yaw) * 12, 5.0, -math.cos(yaw) * 12)
                camera.position = p + back
                camera.look_at(p + Vec3(0, 1.2, 0))
                camera.rotation_z = 0
            else:
                camera.position = p + Vec3(0, 2.45, 0)
                camera.rotation_y = ag.root.rotation_y
                camera.rotation_x = -5
