"""Single pricing source for the Reading Orders runner and the offline dry run.

The runner's spend guard (``RunBudget.pricing``) and ``dry_run_budget.py`` both
read rates from here, so a pilot can never be priced at one rate and guarded at
another. Rates are USD per 1M tokens. Thinking tokens bill at the output rate.

Only ``gemini-4-neon-medium`` has a recorded source (Gamma ui_default_bench
stage3.json, agy 1.1.27). The other rows are reference list prices kept for
comparison; their model IDs predate the current releases and none is pinned.
Re-check the pinned model's price before approving a spend cap.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class PricingRates:
    """Per-1M-token USD billing rates (thinking tokens billed at output rate by default)."""

    input_per_1m_usd: float = 0.0
    output_per_1m_usd: float = 0.0
    cache_read_per_1m_usd: float = 0.0
    bill_thinking_as_output: bool = True

    def compute_cost_usd(
        self,
        input_tokens: int,
        output_tokens: int,
        thinking_tokens: int = 0,
        cache_read_tokens: int = 0,
    ) -> float:
        billable_out = output_tokens + (thinking_tokens if self.bill_thinking_as_output else 0)
        return (
            (input_tokens / 1_000_000.0) * self.input_per_1m_usd
            + (cache_read_tokens / 1_000_000.0) * self.cache_read_per_1m_usd
            + (billable_out / 1_000_000.0) * self.output_per_1m_usd
        )


@dataclass(frozen=True)
class ModelPricing:
    """A candidate model with its CLI, effort and billing rates."""

    model_id: str
    cli: str
    effort: str
    input_per_1m_usd: float
    cache_read_per_1m_usd: float
    output_per_1m_usd: float
    note: str = ""

    def rates(self) -> PricingRates:
        return PricingRates(
            input_per_1m_usd=self.input_per_1m_usd,
            output_per_1m_usd=self.output_per_1m_usd,
            cache_read_per_1m_usd=self.cache_read_per_1m_usd,
            bill_thinking_as_output=True,
        )


DEFAULT_CANDIDATE_MODELS: List[ModelPricing] = [
    ModelPricing(
        model_id="gemini-4-neon-medium",
        cli="agy",
        effort="medium",
        input_per_1m_usd=2.50,
        cache_read_per_1m_usd=0.25,
        output_per_1m_usd=15.00,
        note="Gamma stage3.json:90-102 (agy v1.1.27); thinking billed at output rate",
    ),
    ModelPricing(
        model_id="claude-sonnet-4-5",
        cli="claude",
        effort="medium",
        input_per_1m_usd=3.00,
        cache_read_per_1m_usd=0.30,
        output_per_1m_usd=15.00,
        note="reference list pricing; older model ID, not pinned",
    ),
    ModelPricing(
        model_id="gpt-5.2",
        cli="openai-api",
        effort="medium",
        input_per_1m_usd=1.75,
        cache_read_per_1m_usd=0.175,
        output_per_1m_usd=14.00,
        note="reference list pricing; older model ID, not pinned",
    ),
]

_BY_ID: Dict[str, ModelPricing] = {m.model_id: m for m in DEFAULT_CANDIDATE_MODELS}


def model_pricing(model_id: str) -> ModelPricing:
    """Return the recorded pricing row for model_id; unknown models are refused."""
    try:
        return _BY_ID[model_id]
    except KeyError:
        raise KeyError(
            f"No recorded pricing for {model_id!r}; add it to harness/pricing.py "
            "before using it in a run or a dry run"
        ) from None


def rates_for(model_id: str) -> PricingRates:
    """Billing rates the runner's spend guard uses for model_id."""
    return model_pricing(model_id).rates()
