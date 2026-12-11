"""Record host decisions and reviews without granting fabricated observations."""
from technical_review.domain import ReviewError
from technical_review.application.checks import check_current, check_decision, ref
from technical_review.application.common import Outcome, warning


def submit(engine, args):
    def apply(tx):
        value = args["decision"]
        expected = value.get("entity_revision", 1) - 1 or None
        decision = engine.stamp(args["case_id"], "Decision", value, expected)
        # Validate shape before deterministic policy checks access domain fields.
        from technical_review.domain import validate_submission
        validate_submission("Decision", decision)
        check_decision(tx, decision)
        stored = tx.put_entity("Decision", decision, expected_entity_revision=expected)
        stored = tx.set_projection(ref(stored), {"preparation_status": "review_required"})
        tx.update_case(decision_ref=ref(stored), preparation_status="review_required", phase="review", run_status="waiting_host")
        return {"decision": stored, "next": "Review source meaning, combined requirements and counterevidence before finalizing."}
    return engine.mutate("tr_decision_submit", args, apply)


def review(engine, args):
    def apply(tx):
        value = engine.stamp(args["case_id"], "Review", args["review"])
        from technical_review.domain import validate_submission
        validate_submission("Review", value)
        if value["reviewed_input_revision"] != tx.case["input_revision"]:
            raise ReviewError("stale_review", "The review must name the current input revision.")
        target = check_current(tx, value["target_ref"])
        target_kind = next(row["kind"] for row in tx.list_entities() if row["payload"]["id"] == target["id"])
        allowed = {
            "semantic": {"Claim", "RequirementAssessment", "SolutionPlan"},
            "counterevidence": {"Decision", "Claim", "SolutionPlan"},
            "decision": {"Decision"},
            "change_impact": {"Decision", "SolutionPlan"},
            "experiment_design": {"ExperimentSpec"},
        }
        if target_kind not in allowed[value["kind"]]:
            raise ReviewError("review_target", "This review kind cannot approve that artifact kind.")
        stored = tx.put_entity("Review", value)
        accepted = value["outcome"] == "accept"
        if value["kind"] in {"semantic", "counterevidence"} and target_kind in {"Claim", "RequirementAssessment"}:
            target_reviews = [row["payload"] for row in tx.list_entities("Review")
                              if row["payload"]["target_ref"] == value["target_ref"]
                              and row["payload"]["reviewed_input_revision"] == tx.case["input_revision"]]
            latest_reviews = {r["kind"]: r for r in target_reviews}
            contested = any(r["outcome"] == "rework" for r in latest_reviews.values())
            status = "contested" if contested else "reviewed" if latest_reviews.get("semantic", {}).get("outcome") == "accept" else "pending"
            tx.set_projection(value["target_ref"], {"interpretation_review": status})
        if value["kind"] == "experiment_design":
            refs = [*target["design_review_refs"], ref(stored)]
            tx.set_projection(value["target_ref"], {"design_review_refs": refs})
        if value["kind"] == "change_impact":
            if tx.case["decision_ref"]:
                current_decision = tx.get_entity(tx.case["decision_ref"], kind="Decision")
                allowed_targets = [tx.case["decision_ref"], current_decision["selected_solution_ref"]]
                if value["target_ref"] not in allowed_targets:
                    raise ReviewError("review_target", "Change impact must review the current decision or its selected solution.")
            tx.update_case(change_review_required=not accepted)
        warnings = []
        if target_kind == "Decision":
            refs = [*target["review_refs"], ref(stored)]
            tx.set_projection(value["target_ref"], {"review_refs": refs})
            reviews = [tx.get_entity(r, kind="Review") for r in refs]
            # Later rework on the same review kind supersedes an earlier acceptance.
            latest = {r["kind"]: r for r in reviews if r["reviewed_input_revision"] == tx.case["input_revision"]}
            ready_reviews = all(latest.get(kind, {}).get("outcome") == "accept" for kind in {"decision", "counterevidence"})
            ready = False
            if accepted and ready_reviews:
                try:
                    check_decision(tx, target, final=True)
                    ready = True
                except ReviewError as exc:
                    warnings.append(warning(exc.code, exc.message, [target["id"]]))
            preparation = "ready" if ready else "review_required"
            tx.set_projection(value["target_ref"], {"preparation_status": preparation})
            if tx.case["decision_ref"] == value["target_ref"]:
                tx.update_case(preparation_status=preparation, pending_review_refs=[] if ready else tx.case["pending_review_refs"],
                               run_status="active" if ready else "waiting_host")
        else:
            current = tx.case["decision_ref"]
            if current and not accepted:
                tx.set_projection(current, {"preparation_status": "review_required"})
                tx.update_case(preparation_status="review_required", run_status="waiting_host")
        return Outcome({"review": stored, "target": tx.get_entity(value["target_ref"]),
                        "assurance": "Recorded host/human review declaration; not independent factual certification."}, warnings=warnings)
    return engine.mutate("tr_review_submit", args, apply)
