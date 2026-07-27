from __future__ import annotations

from dataclasses import asdict, dataclass

from mahjong_agent.training.schema import ACTION_SIZE, FEATURE_CHANNELS


@dataclass(frozen=True, slots=True)
class SmallPolicyResNetConfig:
    input_channels: int = FEATURE_CHANNELS
    channels: int = 64
    blocks: int = 8
    action_size: int = ACTION_SIZE
    kernel_size: int = 3
    dropout: float = 0.0

    def __post_init__(self) -> None:
        if self.input_channels <= 0:
            raise ValueError("input_channels must be positive.")
        if self.channels <= 0:
            raise ValueError("channels must be positive.")
        if self.blocks <= 0:
            raise ValueError("blocks must be positive.")
        if self.action_size <= 0:
            raise ValueError("action_size must be positive.")
        if self.kernel_size <= 0 or self.kernel_size % 2 == 0:
            raise ValueError("kernel_size must be a positive odd integer.")
        if not 0.0 <= self.dropout < 1.0:
            raise ValueError("dropout must be in [0, 1).")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> SmallPolicyResNetConfig:
        return cls(
            input_channels=int(value["input_channels"]),
            channels=int(value["channels"]),
            blocks=int(value["blocks"]),
            action_size=int(value["action_size"]),
            kernel_size=int(value.get("kernel_size", 3)),
            dropout=float(value.get("dropout", 0.0)),
        )


def build_policy_model(config: SmallPolicyResNetConfig | None = None):
    torch = require_torch()
    nn = torch.nn
    config = config or SmallPolicyResNetConfig()
    padding = config.kernel_size // 2

    class ResidualBlock(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.conv1 = nn.Conv1d(
                config.channels,
                config.channels,
                config.kernel_size,
                padding=padding,
                bias=False,
            )
            self.norm1 = nn.BatchNorm1d(config.channels)
            self.conv2 = nn.Conv1d(
                config.channels,
                config.channels,
                config.kernel_size,
                padding=padding,
                bias=False,
            )
            self.norm2 = nn.BatchNorm1d(config.channels)
            self.activation = nn.ReLU(inplace=True)
            self.dropout = (
                nn.Dropout(config.dropout)
                if config.dropout > 0
                else nn.Identity()
            )

        def forward(self, inputs):
            residual = inputs
            output = self.activation(self.norm1(self.conv1(inputs)))
            output = self.dropout(output)
            output = self.norm2(self.conv2(output))
            return self.activation(output + residual)

    class SmallPolicyResNet(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.stem = nn.Sequential(
                nn.Conv1d(
                    config.input_channels,
                    config.channels,
                    config.kernel_size,
                    padding=padding,
                    bias=False,
                ),
                nn.BatchNorm1d(config.channels),
                nn.ReLU(inplace=True),
            )
            self.backbone = nn.Sequential(
                *(ResidualBlock() for _ in range(config.blocks))
            )
            self.policy_head = nn.Sequential(
                nn.Conv1d(config.channels, 16, kernel_size=1, bias=False),
                nn.BatchNorm1d(16),
                nn.ReLU(inplace=True),
                nn.Flatten(),
                nn.Linear(16 * 34, config.action_size),
            )

        def forward(self, inputs, legal_mask=None):
            logits = self.policy_head(self.backbone(self.stem(inputs)))
            if legal_mask is not None:
                logits = logits.masked_fill(
                    ~legal_mask.bool(),
                    torch.finfo(logits.dtype).min,
                )
            return logits

    model = SmallPolicyResNet()
    model.model_config = config
    return model


def model_parameter_count(model) -> int:
    return sum(parameter.numel() for parameter in model.parameters())


def resolve_torch_device(torch, requested: str):
    if requested == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA was requested but is not available.")
        return torch.device("cuda")
    if requested == "cpu":
        return torch.device("cpu")
    if requested != "auto":
        raise ValueError("device must be auto, cpu, or cuda.")
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def require_torch():
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError(
            "PyTorch is required for T1 training. Install the project "
            "training extra in a supported Python environment."
        ) from exc
    return torch
