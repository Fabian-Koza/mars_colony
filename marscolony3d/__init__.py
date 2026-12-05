"""Mars Colony 3D — Ursina renderer for the marscolony engine.

Architecture (spec §9, ADR-0001 respected):
    engine (marscolony.rules)  = single source of truth for simulation state
    marscolony3d               = renderer + camera rig + input overlay ONLY
    Never mutate engine state from this package.
"""
__version__ = "0.1.0"
