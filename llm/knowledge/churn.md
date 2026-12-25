# Churn API knowledge

## Customer churn
Customer churn means a customer stops using a service. The churn rate is the
share of customers who leave over a period. The prediction API estimates
individual risk and does not calculate an observed churn rate.

## Prediction inputs
The churn prediction API accepts tenure_months, monthly_charges, contract,
internet_service, and support_calls. Contract values are month-to-month,
one-year, or two-year. Internet service values are dsl, fiber, or none.

## Prediction output
The /predict endpoint returns churn_probability between zero and one and a
model_version. A higher probability indicates greater predicted churn risk.
The score is an estimate, not a certainty.

## Service health
The /health endpoint reports the running model version and training metadata.
The /metrics endpoint exposes Prometheus request, latency, and prediction
metrics.
