"""In-process subject interface. All actions use JSON-compatible values."""

from abc import ABC, abstractmethod


class Subject(ABC):
    name: str
    type = "policy"
    control_mode = "joint_position"
    usage = None  # Per-call price record if available. None preserves unknown pricing.

    def reset(self, rng):
        """Start an episode with a private sampling stream."""
        self.rng = rng

    @abstractmethod
    def act(self, observation: dict) -> dict:
        """Return one action. Only the runner advances simulation time."""
