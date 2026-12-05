"""Color helpers for this ursina version (Color alpha is 0..1, no
color.color()/color.lerp() factories in this build)."""
from ursina import color as _c


def C(r, g, b, a=1.0):
    return _c.Color(r, g, b, a)


def lerp(c1, c2, t):
    return C(*[c1[i] + (c2[i] - c1[i]) * t for i in range(4)])
