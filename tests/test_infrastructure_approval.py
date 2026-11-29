from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from governance.approvals import ApprovalStore
from infrastructure_fix.approval import create_infrastructure_plan
from infrastructure_fix.models import EvidenceRecord, InfrastructureRequest, InvestigationResult, VerifiedTarget
from storage.job_store import JobStore


def test_proposal_is_durable_idempotent_and_cannot_execute_without_authenticated_flow():
    with TemporaryDirectory(dir=".") as directory:
        store = ApprovalStore(JobStore(directory + "/queue.sqlite"))
        request = InfrastructureRequest(incident_id="INC1", session_id="session1", source_platform="servicenow")
        target = VerifiedTarget(account_id="123456789012", region="us-east-1", instance_id="i-0123456789abcdef0", group_name="test", group_arn="arn")
        evidence = [EvidenceRecord(kind="cpu", source="cloudwatch", observed_at=datetime.now(timezone.utc), status="available", details={"value": 90})]
        analysis = InvestigationResult(assessment="capacity_pressure_possible", summary="Capacity may be constrained", evidence_ids=["cpu"])
        with patch("infrastructure_fix.approval.approval_store", store):
            first = create_infrastructure_plan(request=request, target=target, platform="aws", action="scale_out_test_group", evidence=evidence, analysis=analysis)
            second = create_infrastructure_plan(request=request, target=target, platform="aws", action="scale_out_test_group", evidence=evidence, analysis=analysis)
        assert first.approval_id == second.approval_id
        assert first.source_platform == "servicenow"
        assert first.plan[0]["desired_capacity"] == 2
        assert datetime.fromisoformat(first.execution_context["expires_at"]) > datetime.now(timezone.utc) + timedelta(minutes=14)
        assert len(ApprovalStore(store._storage).list()) == 1
        executor = Mock()
        store.register_executor("infrastructure_fix", executor)
        with TestCase().assertRaises(ValueError):
            store.enqueue_approval(first.approval_id, approver="unverified@example.com")
        with TestCase().assertRaises(ValueError):
            store.approve_and_execute(first.approval_id, approver="unverified@example.com")
        executor.assert_not_called()
        store.reject(first.approval_id, approver="reviewer", reason="not now")
        with patch("infrastructure_fix.approval.approval_store", store):
            repeated = create_infrastructure_plan(request=request, target=target, platform="aws", action="scale_out_test_group", evidence=evidence, analysis=analysis)
        assert repeated.status == "REJECTED"
