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

## Lab 6 monitoring

The LLM metrics reuse the existing Prometheus and Grafana stack. No separate
monitoring service is required. The additional scrape job runs every 15 seconds
and adds roughly 35 time series per agent process with the default Python
client settings. Actual memory and disk use depend on retention, replica count
and scrape configuration. This estimate excludes model inference and assumes
the existing monitoring capacity is sufficient. Measure ingestion and storage
before sizing a production deployment.

## Lab 6 LLM cost analysis

This section adds the agent and model serving costs to the Lab 5 comparison.
All dollar amounts in the example are illustrative USD planning assumptions,
not verified Azure prices or a deployment quote. No cloud resources were created.

### Evidence and capacity

- The local Qwen3 1.7B manifest references 1,359,294,303 bytes of model
  data, about 1.36 GB. This is referenced blob size, excluding filesystem
  overhead and container image layers. The persistent Ollama volume keeps
  weights across restarts.
- The Lab 6 README records approximately 3.51 GB for the upstream Linux
  amd64 Ollama image from registry metadata. This is historical metadata,
  not a measured local unpacked image size. Shared layers and platform affect
  actual disk usage. The agent image size remains unmeasured here.
- Compose caps Ollama at 4 GiB and the agent and optional churn API at
  512 MiB each. Together their limits total 5 GiB of host memory, before
  Docker Desktop, the OS and other workloads. Limits do not guarantee that
  inference fits. The optional GPU override also needs compatible GPU
  capacity and drivers. GPU memory is separate from the host memory limit.
- The existing monitoring stack adds scrape, retention and dashboard overhead.
  The LLM registry initially exposes about 35 series per agent process.
  Additional replicas multiply ingestion. The Lab 5 stack retains data for 2 days.
- The recorded native smoke request took 4.3665 seconds end to end once.
  The saved live evaluation scored 0.875 against a threshold of 0.850.
  Neither is a container throughput, peak memory or cloud latency benchmark.
  Cold loads, concurrency and hardware can change both latency and capacity.

### Illustrative monthly scenarios

Use 730 hours per month for always-on components. The following rates are
deliberately hypothetical inputs for demonstrating the calculation.

| Scenario | Assumptions | Example |
|---|---|---|
| AKS CPU lab | Two nodes at $0.08 per node-hour, one load balancer at $0.03 per hour, $10 disks and $5 monitoring ingestion | 2 × 730 × $0.08 + 730 × $0.03 + $10 + $5 = **$153.70/month** |
| Container Apps agent only | 0.5 vCPU and 1 GiB, 100 active replica-hours, $0.05 per vCPU-hour and $0.005 per GiB-hour | 50 × $0.05 + 100 × $0.005 = **$3.00/month** compute |
| Container Apps with CPU model | Same agent plus a hypothetical 2 vCPU / 4 GiB model replica active for 100 hours at the same example rates | $3 + 200 × $0.05 + 400 × $0.005 = **$15.00/month** compute |

These examples exclude request charges, idle billing where applicable, storage,
registry, egress, taxes and any grants or discounts. The AKS example assumes
the workloads and monitoring fit on the nodes. Two small 4 GiB nodes may lack
allocatable memory for Ollama alongside monitoring and system pods. Size
larger nodes or a separate GPU pool if required and recalculate their cost.
GPU SKUs, availability and pricing require a separate estimate.

Scale-to-zero savings depend on actual active time and the hosting plan.
A model replica can remain active even when the agent is idle, and loading
weights adds cold-start time. The agent-only example excludes model hosting.
Confirm whether the chosen platform supports the required persistent storage,
CPU or GPU configuration and scaling behavior in the target region.
Use the Azure calculator with the actual region, SKU, active and idle usage,
storage, monitoring retention and traffic before making a budget decision.
