"""Confidence-Gated Autonomy Tier Selector (§114).

Compares the classifier's confidence score against a pre-set floor. Below
the floor, the engine is restricted to non-committed, easily-reversible
actions regardless of what a learned bandit policy would otherwise
recommend — a hard safety constraint independent of whether the bandit has
learned the "right" answer yet. Optionally supports a middle tier where
committed actions are permitted but flagged for human review rather than
applied fully silently.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AutonomyTier(str, Enum):
    RESTRICTED = "restricted"     # confidence < floor: safe strategies only
    FLAGGED = "flagged"           # floor <= confidence < silent_floor: full range, flagged for review
    SILENT = "silent"             # confidence >= silent_floor: full range, acts silently


@dataclass
class ConfidenceGate:
    floor: float = 0.4
    silent_floor: float = 0.75

    def tier(self, confidence: float) -> AutonomyTier:
        if confidence < self.floor:
            return AutonomyTier.RESTRICTED
        if confidence < self.silent_floor:
            return AutonomyTier.FLAGGED
        return AutonomyTier.SILENT

    def restrict_to_safe(self, confidence: float) -> bool:
        return self.tier(confidence) == AutonomyTier.RESTRICTED
