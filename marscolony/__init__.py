"""Mars Colony — simulation engine (headless deterministic tick engine, ADR-0001).

0.3.0-engine: ADR-conformant build on the `engine` branch — terrain/deposit
layering (ADR-0004), three terminal outcomes (ADR-0006), declarative
scenarios (ADR-0007), attributed trace headers (ADR-0008).

0.4.0-engine: ADR-0010 maintenance loop — structure integrity + tiered
output + breakdown events + the `repair` action, enabled per scenario via
a `degradation` block. Scenarios without degradation stay byte-identical
to 0.3.0 (state shape and hashes unchanged); 0.3.0 traces replay only with
0.3.x code."""

__version__ = "0.4.0-engine"
