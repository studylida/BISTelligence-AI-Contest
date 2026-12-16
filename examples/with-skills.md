# With and without skills

Two side-by-side trials, one published benchmark and a follow-up review.

## Idea Grill

> We have monitoring data. Where do we start?

| Plain request | With all three skill instructions |
|---|---|
| Assumed website performance was the goal and suggested metrics. | Asked whether the team needed alerts, root-cause investigation, or a trend report. |

Once the user chose a morning shortlist of unusual APIs, both answers suggested comparing the same weekday and time. **The useful difference was the first question.** This trial supplied all three instructions. It did not isolate Idea Grill.

[Follow the next question in a production-line example](event-history.md)

## Open-Scout

> We want a single alert within five minutes of an equipment fault. What can we reuse?

| Web search | Web search with Open-Scout |
|---|---|
| Suggested Kapacitor and [industrial temperature data](https://github.com/numenta/NAB/blob/master/data/README.md). | Also chose Kapacitor, considered [Alertmanager’s repeat interval](https://prometheus.io/docs/alerting/latest/configuration/#route) and proposed [train compressor data](https://archive.ics.uci.edu/dataset/791/metropt%203%20dataset). |

**The test data changed. The recommended tool stayed the same.** Open-Scout searched code, papers, community discussions and the web. The final links could not be traced directly to the collector’s results.

In a separate [signal search](analysis-method.md#공개-조사에서-찾은-단서), short code queries led to [the implementation docs](https://dtaidistance.readthedocs.io/en/latest/modules/subsequence/subsequencealignment.html). Research terms turned up [a study on finding individual strides](https://www.mdpi.com/1424-8220/15/3/6419). We checked the API documentation and the abstract. Sensor performance remains untested.

## Tech Review

### How did random guesses reach 0.969 F1?

**Published result** from [Kim et al., Table 2, SWaT, Case 1](https://arxiv.org/pdf/2109.05257#page=6). The authors generated anomaly scores at random.

| Scoring rule | F1 |
|---|---:|
| Score each timestamp | 0.216 |
| Credit the entire anomaly interval for one hit | **0.969** |

**Before adopting a detector, run the same baseline under the same scoring rule.** For early warnings, also check when the first alert arrived. The paper reports averages over five random seeds and uses thresholds chosen for the best score.

### What did a second review catch?

We gave Tech Review the original equipment alert recommendation above. It relied on `stateChangesOnly()` to avoid repeats. A noisy signal can briefly cross back to normal during a single fault, then trigger another alert.

**Try the existing [reset condition](https://docs.influxdata.com/kapacitor/v1/reference/nodes/alert_node/#critreset) before writing a deduplication service.** Test a noisy fault and a genuine recovery followed by a second fault.

<details>
<summary>Trial conditions and limits</summary>

- December 15, 2026. One pair of runs per initial prompt. GPT-6.2 Sol for monitoring, GPT-6.3 Astra for equipment alerts. Each pair used the same model and initial request.
- The equipment trial explicitly requested Open-Scout. The collector ran once. Both runs had access to web search.
- The original web answer already flagged the five-minute sampling interval. The review added the threshold-crossing test.
- The equipment review covered documentation and code. No live delivery or production performance was measured.

</details>

[Back to Idea Flow](../README.md) · [Current skill checks](../docs/STATUS.md)
