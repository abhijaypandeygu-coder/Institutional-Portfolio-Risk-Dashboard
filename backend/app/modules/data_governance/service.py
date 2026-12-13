"""Service layer for M22 Data Lineage, Certification, Approvals & Change Management."""
from collections import deque
from datetime import datetime, timezone
from typing import Any, Dict, List, Set
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.data_governance.models import (
    ApprovalStatus,
    CertificationStatus,
    ChangeManagementRequest,
    ChangeStatus,
    DataCertification,
    GovernanceApprovalRequest,
    GovernedDataset,
    GovernedDatasetVersion,
    LineageEdge,
)
from backend.app.modules.data_governance.schemas import (
    ApprovalCreate,
    ApprovalDecisionRequest,
    CertificationCreate,
    CertificationDecisionRequest,
    ChangeRequestCreate,
    DatasetVersionCreate,
    GovernedDatasetCreate,
    LineageEdgeCreate,
)


class DataGovernanceService:
    """Manages M22 lineage, version-bound certifications, SOD approvals, and change requests."""

    @staticmethod
    async def register_dataset(
        db: AsyncSession, payload: GovernedDatasetCreate
    ) -> GovernedDataset:
        ds = GovernedDataset(
            dataset_code=payload.dataset_code.upper(),
            dataset_name=payload.dataset_name,
            data_domain=payload.data_domain.upper(),
            source_system=payload.source_system.upper(),
            business_owner=payload.business_owner,
            technical_owner=payload.technical_owner,
            data_steward=payload.data_steward,
        )
        db.add(ds)
        await db.flush()
        await db.refresh(ds)
        return ds

    @staticmethod
    async def create_dataset_version(
        db: AsyncSession, payload: DatasetVersionCreate
    ) -> GovernedDatasetVersion:
        ds = (
            await db.execute(
                select(GovernedDataset).where(GovernedDataset.dataset_id == payload.dataset_id)
            )
        ).scalar_one()
        next_ver = ds.current_version + 1
        ds.current_version = next_ver
        ver = GovernedDatasetVersion(
            dataset_id=payload.dataset_id,
            version_number=next_ver,
            granularity=payload.granularity.value,
            source_provider=payload.source_provider.upper(),
            source_batch_or_file=payload.source_batch_or_file,
            source_timestamp=payload.source_timestamp,
            provenance_metadata=payload.provenance_metadata,
        )
        db.add(ver)
        await db.flush()
        await db.refresh(ver)
        return ver

    @staticmethod
    async def add_lineage_edge(
        db: AsyncSession, payload: LineageEdgeCreate
    ) -> LineageEdge:
        edge = LineageEdge(
            parent_version_id=payload.parent_version_id,
            child_version_id=payload.child_version_id,
            transformation_name=payload.transformation_name,
            transformation_version=payload.transformation_version,
            source_module=payload.source_module.upper(),
            granularity=payload.granularity.value,
            transformation_config=payload.transformation_config,
        )
        db.add(edge)
        await db.flush()
        await db.refresh(edge)
        return edge

    @staticmethod
    async def traverse_lineage(
        db: AsyncSession, version_id: str
    ) -> Dict[str, Any]:
        """Return both upstream ancestors and downstream descendants for a dataset version."""
        edges = list((await db.execute(select(LineageEdge))).scalars().all())
        up_adj: Dict[str, List[str]] = {}
        down_adj: Dict[str, List[str]] = {}
        for e in edges:
            down_adj.setdefault(e.parent_version_id, []).append(e.child_version_id)
            up_adj.setdefault(e.child_version_id, []).append(e.parent_version_id)

        def _bfs(start: str, adj: Dict[str, List[str]]) -> List[str]:
            visited: Set[str] = {start}
            q = deque([start])
            order: List[str] = []
            while q:
                curr = q.popleft()
                for nxt in adj.get(curr, []):
                    if nxt not in visited:
                        visited.add(nxt)
                        order.append(nxt)
                        q.append(nxt)
            return order

        return {
            "version_id": version_id,
            "upstream_versions": _bfs(version_id, up_adj),
            "downstream_versions": _bfs(version_id, down_adj),
        }

    @staticmethod
    async def create_certification(
        db: AsyncSession, payload: CertificationCreate
    ) -> DataCertification:
        cert = DataCertification(
            dataset_id=payload.dataset_id,
            version_id=payload.version_id,
            requested_by=payload.requested_by,
            status=CertificationStatus.SUBMITTED.value,
            checklist_passed=payload.checklist_passed,
            conditions_or_notes=payload.conditions_or_notes,
            valid_until=payload.valid_until,
        )
        db.add(cert)
        await db.flush()
        await db.refresh(cert)
        return cert

    @staticmethod
    async def decide_certification(
        db: AsyncSession, certification_id: str, req: CertificationDecisionRequest
    ) -> DataCertification:
        cert = (
            await db.execute(
                select(DataCertification).where(
                    DataCertification.certification_id == certification_id
                )
            )
        ).scalar_one()
        if req.reviewer_id == cert.requested_by:
            raise ValueError("Separation of duties: requester cannot certify their own dataset.")
        if req.decision in (
            CertificationStatus.CERTIFIED,
            CertificationStatus.CERTIFIED_WITH_CONDITIONS,
        ) and not cert.checklist_passed:
            raise ValueError("Cannot certify dataset when certification checklist has not passed.")
        cert.reviewer_id = req.reviewer_id
        cert.status = req.decision.value
        if req.notes:
            cert.conditions_or_notes = req.notes
        await db.flush()
        await db.refresh(cert)
        return cert

    @staticmethod
    async def create_approval_request(
        db: AsyncSession, payload: ApprovalCreate
    ) -> GovernanceApprovalRequest:
        apr = GovernanceApprovalRequest(**payload.model_dump())
        db.add(apr)
        await db.flush()
        await db.refresh(apr)
        return apr

    @staticmethod
    async def decide_approval(
        db: AsyncSession, approval_id: str, req: ApprovalDecisionRequest
    ) -> GovernanceApprovalRequest:
        apr = (
            await db.execute(
                select(GovernanceApprovalRequest).where(
                    GovernanceApprovalRequest.approval_id == approval_id
                )
            )
        ).scalar_one()
        if apr.status != ApprovalStatus.PENDING.value:
            raise ValueError(f"Approval {approval_id} is already finalized ({apr.status}).")
        if apr.require_separation_of_duties and req.approver_id == apr.requester_id:
            raise ValueError("Separation of duties: requester cannot approve their own request.")
        if not req.approved and not (req.decision_notes and req.decision_notes.strip()):
            raise ValueError("Mandatory rejection reason is required when rejecting an approval.")

        apr.approver_id = req.approver_id
        apr.status = ApprovalStatus.APPROVED.value if req.approved else ApprovalStatus.REJECTED.value
        apr.decision_notes = req.decision_notes
        apr.decided_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(apr)
        return apr

    @staticmethod
    async def create_change_request(
        db: AsyncSession, payload: ChangeRequestCreate
    ) -> ChangeManagementRequest:
        chg = ChangeManagementRequest(
            title=payload.title,
            change_category=payload.change_category.upper(),
            requester_id=payload.requester_id,
            business_justification=payload.business_justification,
            affected_modules=payload.affected_modules,
            affected_datasets=payload.affected_datasets,
            affected_models=payload.affected_models,
            rollback_plan=payload.rollback_plan,
            is_emergency=payload.is_emergency,
            status=ChangeStatus.SUBMITTED.value,
        )
        db.add(chg)
        await db.flush()
        await db.refresh(chg)
        return chg

    @staticmethod
    async def approve_change(
        db: AsyncSession, change_id: str, actor_id: str
    ) -> ChangeManagementRequest:
        chg = (
            await db.execute(
                select(ChangeManagementRequest).where(
                    ChangeManagementRequest.change_id == change_id
                )
            )
        ).scalar_one()
        if actor_id == chg.requester_id and not chg.is_emergency:
            raise ValueError("Separation of duties: requester cannot approve their own change request.")
        chg.approved_by = actor_id
        chg.status = ChangeStatus.APPROVED.value
        await db.flush()
        await db.refresh(chg)
        return chg

    @staticmethod
    async def verify_change(
        db: AsyncSession, change_id: str, actor_id: str
    ) -> ChangeManagementRequest:
        chg = (
            await db.execute(
                select(ChangeManagementRequest).where(
                    ChangeManagementRequest.change_id == change_id
                )
            )
        ).scalar_one()
        chg.verified_by = actor_id
        chg.status = ChangeStatus.VERIFIED.value
        await db.flush()
        await db.refresh(chg)
        return chg

    @staticmethod
    async def list_datasets(db: AsyncSession) -> List[GovernedDataset]:
        return list((await db.execute(select(GovernedDataset))).scalars().all())

    @staticmethod
    async def list_approvals(db: AsyncSession) -> List[GovernanceApprovalRequest]:
        return list((await db.execute(select(GovernanceApprovalRequest))).scalars().all())

    @staticmethod
    async def list_changes(db: AsyncSession) -> List[ChangeManagementRequest]:
        return list((await db.execute(select(ChangeManagementRequest))).scalars().all())
