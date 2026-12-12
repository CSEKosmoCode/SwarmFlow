"""Version-one adaptive routing defaults and configuration validation."""

from dataclasses import dataclass, replace
from math import isfinite

from swarmflow.domain import RunConfig


@dataclass(frozen=True, slots=True)
class PolicyDefaults:
    freshness_ms: int = 1_500
    commitment_horizon_ms: int = 60_000
    commitment_grace_ms: int = 8_000
    ant_attempts: int = 24
    ant_max_hops: int = 24
    trail_half_life_ms: int = 60_000
    trail_floor: float = 0.2
    trail_initial: float = 1.0
    trail_maximum: float = 4.0
    trail_reward_scale: float = 1.0


DEFAULTS = PolicyDefaults()


def resolve_defaults(config: RunConfig) -> PolicyDefaults:
    integer_minimums = {
        "freshness_ms": 1,
        "commitment_horizon_ms": 0,
        "commitment_grace_ms": 1,
        "ant_attempts": 0,
        "ant_max_hops": 1,
        "trail_half_life_ms": 1,
    }
    score_fields = {
        "trail_floor",
        "trail_initial",
        "trail_maximum",
        "trail_reward_scale",
    }
    for key, value in config.parameters.items():
        if key in integer_minimums:
            minimum = integer_minimums[key]
            if type(value) is not int or value < minimum:
                raise ValueError(f"{key} must be an integer of at least {minimum}.")
        elif key in score_fields:
            if type(value) not in (int, float) or not isfinite(value) or value <= 0:
                raise ValueError(f"{key} must be a positive finite number.")
        else:
            raise ValueError(f"Unknown adaptive routing parameter {key!r}.")

    defaults = replace(DEFAULTS, **config.parameters)
    if (
        defaults.ant_attempts > DEFAULTS.ant_attempts
        or defaults.ant_max_hops > DEFAULTS.ant_max_hops
    ):
        raise ValueError("Ant attempts and per-attempt hops are each capped at 24.")
    if not defaults.trail_floor <= defaults.trail_initial <= defaults.trail_maximum:
        raise ValueError(
            "Trail scores must satisfy trail_floor <= trail_initial <= trail_maximum."
        )
    return defaults
