"""
Ablation Configuration Definitions (C0--C5)

Controls which MCPS enforcement layers are active during evaluation.
Each configuration is immutable (frozen dataclass) to ensure reproducibility.
"""

from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class AblationConfig:
    """
    Immutable configuration for ablation study.

    Each flag controls whether a specific MCPS layer is enabled:
    - v1_enabled: Identity verification (ECDSA, expiry, trust level)
    - v2_0_enabled: Capability enforcement (implicit deny, constraints)
    - v2_1_enabled: Audit chain integrity (Merkle chain)
    - v2_2_enabled: Time-window permission gates
    - v2_3_enabled: Delegation token verification (RFC 8693)

    Attributes:
        config_id: Unique identifier (C0, C1, ..., C5)
        label: Human-readable description
        v1_enabled: Identity layer active
        v2_0_enabled: Capability enforcement layer active
        v2_1_enabled: Audit chain layer active
        v2_2_enabled: Time-window layer active
        v2_3_enabled: Delegation layer active
        benign_mode: How to handle benign scenarios ("interleaved" or "separate")
    """
    config_id: str
    label: str
    v1_enabled: bool
    v2_0_enabled: bool
    v2_1_enabled: bool
    v2_2_enabled: bool
    v2_3_enabled: bool
    benign_mode: str = "interleaved"

    def __post_init__(self):
        """Validate configuration integrity."""
        if self.config_id not in ["C0", "C1", "C2", "C3", "C4", "C5"]:
            raise ValueError(f"Invalid config_id: {self.config_id}")
        if self.benign_mode not in ["interleaved", "separate"]:
            raise ValueError(f"Invalid benign_mode: {self.benign_mode}")

    @property
    def layer_count(self) -> int:
        """Count how many layers are enabled in this configuration."""
        return sum([
            self.v1_enabled,
            self.v2_0_enabled,
            self.v2_1_enabled,
            self.v2_2_enabled,
            self.v2_3_enabled,
        ])

    def __repr__(self) -> str:
        """Return configuration summary."""
        layers = []
        if self.v1_enabled:
            layers.append("v1.0")
        if self.v2_0_enabled:
            layers.append("v2.0")
        if self.v2_1_enabled:
            layers.append("v2.1")
        if self.v2_2_enabled:
            layers.append("v2.2")
        if self.v2_3_enabled:
            layers.append("v2.3")
        layers_str = " + ".join(layers) if layers else "None"
        return f"AblationConfig({self.config_id}: {layers_str})"


# Canonical ablation configuration suite
# Each builds incrementally on the previous to isolate layer contributions

ABLATION_CONFIGS: List[AblationConfig] = [
    AblationConfig(
        config_id="C0",
        label="Baseline (no enforcement)",
        v1_enabled=False,
        v2_0_enabled=False,
        v2_1_enabled=False,
        v2_2_enabled=False,
        v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C1",
        label="v1.0 only (identity verification)",
        v1_enabled=True,
        v2_0_enabled=False,
        v2_1_enabled=False,
        v2_2_enabled=False,
        v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C2",
        label="v1.0 + v2.0 (+ capability enforcement)",
        v1_enabled=True,
        v2_0_enabled=True,
        v2_1_enabled=False,
        v2_2_enabled=False,
        v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C3",
        label="v1.0 + v2.0 + v2.1 (+ audit chain)",
        v1_enabled=True,
        v2_0_enabled=True,
        v2_1_enabled=True,
        v2_2_enabled=False,
        v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C4",
        label="v1.0 + v2.0 + v2.1 + v2.2 (+ time windows)",
        v1_enabled=True,
        v2_0_enabled=True,
        v2_1_enabled=True,
        v2_2_enabled=True,
        v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C5",
        label="Full system (all layers enabled)",
        v1_enabled=True,
        v2_0_enabled=True,
        v2_1_enabled=True,
        v2_2_enabled=True,
        v2_3_enabled=True,
    ),
]

# Convenience lookup table
CONFIG_BY_ID = {cfg.config_id: cfg for cfg in ABLATION_CONFIGS}


def get_config(config_id: str) -> AblationConfig:
    """
    Retrieve a configuration by ID.

    Args:
        config_id: Configuration identifier (C0--C5)

    Returns:
        AblationConfig instance

    Raises:
        KeyError: If config_id not found
    """
    if config_id not in CONFIG_BY_ID:
        raise KeyError(f"Unknown config_id: {config_id}. Valid options: {list(CONFIG_BY_ID.keys())}")
    return CONFIG_BY_ID[config_id]


def list_configs() -> List[AblationConfig]:
    """Return all ablation configurations in order."""
    return ABLATION_CONFIGS
