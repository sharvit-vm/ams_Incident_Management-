"""Build a reviewable, non-executing infrastructure remediation proposal."""
from datetime import datetime, timedelta, timezone
from uuid import NAMESPACE_URL, uuid5

from governance.approvals import RemediationPlan, approval_store
from observability.agent_trace import current_trace_context


def create_infrastructure_plan(*, request, target, platform, action, evidence, analysis):
    if not request.session_id:
        raise ValueError("A workflow session ID is required for durable infrastructure proposals")
    if platform == "aws" and action == "scale_out_test_group":
        target_data = {key: getattr(target, key) for key in ("account_id", "region", "instance_id", "group_name", "group_arn")}
        proposed_action = "Increase the verified Auto Scaling group desired capacity from 1 to 2."
        impact = "Adds one instance and can increase AWS cost; recovery is not guaranteed."
        target_type = "aws_autoscaling_group"
        steps = [{"action": action, "expected_current_capacity": 1, "desired_capacity": 2}]
    elif platform == "onprem" and action == "enable_prepared_rate_limit":
        target_data = {"target_id": target.target_id, "host": target.host, "endpoint": target.endpoint}
        proposed_action = f"Enable the prepared rate limit for {target.endpoint} on the verified test target."
        impact = "Excess requests may be delayed or rejected; recovery is not guaranteed."
        target_type = "onprem_endpoint"
        steps = [{"action": action, "endpoint": target.endpoint}]
    else:
        raise ValueError("Unsupported infrastructure action")
    now = datetime.now(timezone.utc)
    approval_id = str(uuid5(NAMESPACE_URL, f"ams-infrastructure:{request.session_id}:{platform}:{action}"))
    plan = RemediationPlan(
        approval_id=approval_id, agent_type="infrastructure_fix", target_type=target_type,
        source_platform=request.source_platform, issue_id=request.incident_id,
        issue_summary=f"Infrastructure investigation for {request.incident_id}: {analysis.summary[:500]}",
        confidence=0.0, recommended_action=proposed_action, expected_impact=impact,
        estimated_execution_time="Requires executor and post-action verification", risk_level="high",
        evidence=[item.model_dump(mode="json") for item in evidence], plan=steps,
        execution_context={"platform": platform, "action": action, "target": target_data,
                           "expires_at": (now + timedelta(minutes=15)).isoformat()},
        session_id=request.session_id, trace_context=current_trace_context(),
    )
    return approval_store.create_if_absent(plan)
