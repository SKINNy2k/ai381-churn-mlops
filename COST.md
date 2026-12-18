# Cost comparison (illustrative, not a quote)

This is a planning comparison for the churn API. Azure prices depend on region, currency,
agreement, exact SKU, and usage. The figures below are cost drivers and rough monthly
planning ranges, not verified live prices. Use the [Azure Pricing Calculator](https://azure.microsoft.com/pricing/calculator/)
for a region-specific quote before creating resources.

## Assumptions

- One always-on small Linux node pool with two small nodes, each approximately 2 vCPU / 4 GiB,
  running 730 hours/month; this is a deliberately small lab footprint.
- AKS Free control-plane tier, one standard load balancer/public IP, modest managed disks,
  and a small Prometheus/Grafana installation on the same nodes.
- No reserved-instance discounts, credits, outbound data transfer, log ingestion, or support plan.
- Container Apps uses the Consumption plan with minimum replicas set to zero, 0.5 vCPU and
  1 GiB per active replica, low lab traffic, and no dedicated workload profile.

## Comparison

| Option | What is billed | Rough monthly planning view | Notes |
|---|---|---:|---|
| AKS, two small nodes | Two VM instances and disks run continuously; load balancer/public IP; monitoring storage/ingestion; possible bandwidth. Free AKS tier has no control-plane fee. | **About $100–$220/month** | VM size and region dominate. Keeping Prometheus/Grafana and both nodes always on means scale-to-zero is not available for the cluster. Standard/Premium AKS control-plane tiers add their own fee. |
| Azure Container Apps, scale-to-zero | CPU and memory while replicas are active, plus requests beyond included grant; logs and network egress can add cost. | **Often $0–$20/month for light lab use** | Consumption plan has monthly free grants (currently shown by Microsoft as 180,000 vCPU-seconds, 360,000 GiB-seconds, and 2 million requests per subscription). With zero replicas, idle app compute can stop, but logging and associated resources may still cost money. Cold starts apply. |

The ranges are **estimates**, not prices retrieved from a specific Azure subscription or quote.
The official [AKS pricing page](https://azure.microsoft.com/pricing/details/kubernetes-service/)
states that cluster compute and networking are charged separately from its management tier.
The official [Container Apps pricing page](https://azure.microsoft.com/pricing/details/container-apps/)
describes per-second consumption pricing and the monthly free grant. Prices and grants can change.

For a reproducible estimate, enter the selected region and actual VM SKU, disk type, load
balancer, monitoring retention/ingestion, Container Apps vCPU/memory, and expected active
seconds into the calculator. Compare the same traffic assumptions and include outbound data.
