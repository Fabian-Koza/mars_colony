"""Atmosphere, day/night cycle and dust storms (spec §2)."""
import math
from .c3 import C, lerp
from ursina import color, DirectionalLight, AmbientLight, scene, Vec3

DAY_SKY = C(0.85, 0.55, 0.35)     # pale orange Mars day
DUSK_SKY = C(0.45, 0.22, 0.14)
NIGHT_SKY = C(0.16, 0.12, 0.13)
STORM_TINT = C(0.62, 0.34, 0.18)


class MarsEnv:
    def __init__(self, app, sol_duration=120.0):
        self.app = app
        self.sol_duration = sol_duration      # real seconds per sol
        self.t = 0.32                         # start mid-morning
        scene.fog_color = DAY_SKY
        scene.fog_density = (500, 2500)
        self.sun = DirectionalLight(shadows=False)
        self.sun.color = C(1.0, 0.85, 0.70)
        self.ambient = AmbientLight(color=C(0.55, 0.42, 0.35))
        scene.light_source = self.sun
        self.storm = 0.0                      # 0 clear -> 1 full storm
        self.storm_target = 0.0
        self.sky = None
        self.dust = None
        try:
            from ursina import ParticleSystem
            self.dust = ParticleSystem(
                texture="default_circle", scale=0.06, velocity=(6, 0, 0),
                gravity=0, emit_rate=300, field_of_view=360, emit_radius=120,
                color=C(0.8, 0.55, 0.35, 0.35), max_particles=900)
            self.dust.emit_rate = 300
            self.dust.enabled = False
        except Exception:
            self.dust = None

    def set_storm(self, on):
        self.storm_target = 1.0 if on else 0.0

    def update(self, dt):
        self.t = (self.t + dt / self.sol_duration) % 1.0
        self.storm += (self.storm_target - self.storm) * min(1, dt * 0.7)
        ang = self.t * 360
        sun_el = math.sin(math.radians(ang))
        sun_az = math.radians(ang - 90)
        self.sun.direction = (math.cos(sun_az) * 90,
                              -max(-10, sun_el * 60),
                              math.sin(sun_az) * 90)
        if sun_el > 0.15:
            sky, amb, sun_c = DAY_SKY, C(0.55, 0.42, 0.35), \
                C(1.0, 0.85, 0.70)
        elif sun_el > -0.05:
            sky, amb, sun_c = DUSK_SKY, C(0.35, 0.22, 0.16), \
                C(1.0, 0.5, 0.3)
        else:
            sky, amb, sun_c = NIGHT_SKY, C(0.30, 0.26, 0.32), \
                C(0.5, 0.5, 0.65)
        sky = lerp(sky, STORM_TINT, self.storm)
        amb = amb * (1 - 0.55 * self.storm)
        sun_c = sun_c * (1 - 0.7 * self.storm)
        self.app.engine.set_background_color(sky)
        scene.fog_color = sky
        if self.sky is not None:
            self.sky.color = lerp(sky, C(1, 1, 1, 1), 0.25)
        scene.fog_density = (500 - 440 * self.storm, 2500 - 2150 * self.storm)
        self.ambient.color = amb
        self.sun.color = sun_c
        if self.dust:
            self.dust.enabled = self.storm > 0.15
            self.dust.emit_rate = int(900 * self.storm)
            pos = self.app.camera.position
            self.dust.world_position = (pos.x, pos.y, pos.z)
        return sun_el
