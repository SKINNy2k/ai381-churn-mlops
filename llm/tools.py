"""The sole allowed tool calls the existing churn prediction API."""

import os

import httpx
from pydantic import BaseModel, ConfigDict, Field

from llm.guardrails import Customer


class Prediction(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    churn_probability: float = Field(ge=0, le=1, strict=True)
    model_version: str = Field(min_length=1, max_length=128)


class ChurnToolError(RuntimeError):
    """The churn API could not return a valid prediction."""


class ChurnTool:
    def __init__(self, base_url: str, timeout: float = 10, transport: httpx.BaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.transport = transport

    @classmethod
    def from_env(cls) -> "ChurnTool":
        return cls(os.getenv("CHURN_API_URL", "http://churn-api.ai381.svc.cluster.local:8000"))

    def predict(self, customer: Customer) -> Prediction:
        # Only validated customer fields are sent to the fixed, operator-configured endpoint.
        try:
            customer = Customer.model_validate(customer)
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                response = client.post(f"{self.base_url}/predict", json=customer.model_dump())
                response.raise_for_status()
                return Prediction.model_validate(response.json())
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ChurnToolError("Churn prediction failed") from exc
