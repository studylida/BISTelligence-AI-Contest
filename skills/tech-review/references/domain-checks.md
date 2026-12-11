# Decision checks by technical field

Use only the sections relevant to the idea. Turn each applicable check into a requirement, verification question or comparison condition. These are investigation guides, not predetermined recommendations or built-in product engines. Define representative user tasks and explicit pass criteria before measuring candidates.

## Search and RAG

Check document types and languages, retrieval of required facts and conditions, table/heading preservation, fresh-version selection, access boundaries, evidence citations, follow-up questions, missing-source handling, latency and cost. Diagnose separately whether information was lost during extraction, not retrieved, excluded from final context, misinterpreted or badly presented. Compare against simple lexical search and direct reading where appropriate; select a more complex retrieval pipeline only when it improves relevant outcomes.

## Documents and vision

Check real scan quality, layouts, handwriting, tables, languages, OCR versus semantic extraction, field accuracy, uncertainty and human correction burden. Prevent repeated pages or near-duplicates from contaminating evaluation splits. Preserve page/region references and distinguish bounding-box detection from correct interpretation. Check image/data usage terms and hardware.

## Time series

Check time ordering, missing values, sampling interval, units, drift, forecast horizon, acceptable false alarms and intervention cost. Use time-respecting splits and a realistic simple baseline. Avoid future information in features or normalization. Differentiate forecasting, anomaly detection and diagnosis; a good score for one is not evidence for the other.

## Data pipelines

Check source systems, schema evolution, ordering, retries, duplicate records, checkpoint recovery, backfills, late data, throughput, operating cost and access. Compare complete ingestion-to-consumption paths. A connector's presence does not establish reliable delivery semantics or a supported deployment environment.

## Workflow automation

Check inputs, actor permissions, existing interfaces, ambiguous state, idempotency, external side effects, interruption/retry and human correction. Identify actions safe to retry and actions requiring confirmation or a verified receipt. Measure representative task completion and recovery, not only a successful ideal sequence.

## Speech and real time

Check supported language, accent, noise, turn taking, buffering, streaming availability, end-to-end latency, interruption and concurrent use. Separate per-stage benchmark latency from the user's full interaction. Include consent and usage constraints where relevant to the request; do not infer them from technical access.

## Infrastructure and operations

Check OS/architecture, deployment model, network and storage needs, workload, observability, failure recovery, upgrades, backward compatibility, maintenance, security advisories and total operating effort. An active repository or high star count is not itself a reliability result. Define realistic load and recovery criteria before experiments.

## New SaaS functionality

Check the intended user outcome, existing product features, commercial alternatives, integration and identity, tenant isolation, data export, plan limits and expected usage. Keep market assumptions explicit. Public sources cannot establish that customers will pay; when this uncertainty is decisive, make customer validation an actionable condition rather than inventing demand.

## Cross-field solution checks

For the assembled solution, verify interface compatibility, deployment and data boundaries, end-to-end resource use, cumulative cost and recovery behavior. Record adaptation and integration work instead of labelling the entire stack “Adopt” because its components are available. Include a change trigger: identify which altered requirement or new evidence would reverse the recommendation.
