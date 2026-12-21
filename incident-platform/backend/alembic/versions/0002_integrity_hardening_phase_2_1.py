"""phase 2.1 database integrity hardening

Revision ID: 0002_integrity_hardening
Revises: 0001_initial_schema
Create Date: 2026-12-19
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0002_integrity_hardening"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _assert_no_legacy_inconsistencies() -> None:
    """Abort before DDL if existing rows cannot satisfy the new invariants."""
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM telemetry_events e
                JOIN services s ON s.id = e.service_id
                WHERE e.service_id IS NOT NULL AND s.target_id <> e.target_id
            ) THEN RAISE EXCEPTION 'Phase 2.1 aborted: telemetry event service target mismatch exists'; END IF;

            IF EXISTS (
                SELECT 1 FROM dependency_edges d
                JOIN services s ON s.id = d.source_service_id
                WHERE s.target_id <> d.target_id
            ) OR EXISTS (
                SELECT 1 FROM dependency_edges d
                JOIN services s ON s.id = d.destination_service_id
                WHERE s.target_id <> d.target_id
            ) THEN RAISE EXCEPTION 'Phase 2.1 aborted: dependency edge service target mismatch exists'; END IF;

            IF EXISTS (
                SELECT 1 FROM hypotheses h
                JOIN incidents i ON i.id = h.incident_id
                JOIN services s ON s.id = h.suspected_service_id
                WHERE h.suspected_service_id IS NOT NULL AND s.target_id <> i.target_id
            ) THEN RAISE EXCEPTION 'Phase 2.1 aborted: hypothesis suspected service target mismatch exists'; END IF;

            IF EXISTS (
                SELECT 1 FROM evidence e
                JOIN incidents i ON i.id = e.incident_id
                JOIN telemetry_events t ON t.id = e.telemetry_event_id
                WHERE e.telemetry_event_id IS NOT NULL AND t.target_id <> i.target_id
            ) THEN RAISE EXCEPTION 'Phase 2.1 aborted: evidence telemetry target mismatch exists'; END IF;

            IF EXISTS (
                SELECT 1 FROM evidence e
                JOIN hypotheses h ON h.id = e.hypothesis_id
                WHERE e.hypothesis_id IS NOT NULL AND h.incident_id <> e.incident_id
            ) THEN RAISE EXCEPTION 'Phase 2.1 aborted: evidence hypothesis incident mismatch exists'; END IF;

            IF EXISTS (
                SELECT 1 FROM reports r
                JOIN hypotheses h ON h.id = r.selected_hypothesis_id
                WHERE r.selected_hypothesis_id IS NOT NULL AND h.incident_id <> r.incident_id
            ) THEN RAISE EXCEPTION 'Phase 2.1 aborted: report selected hypothesis incident mismatch exists'; END IF;

            IF EXISTS (
                SELECT 1 FROM approval_decisions a
                JOIN reports r ON r.id = a.report_id
                WHERE a.report_id IS NOT NULL AND r.incident_id <> a.incident_id
            ) THEN RAISE EXCEPTION 'Phase 2.1 aborted: approval decision report incident mismatch exists'; END IF;

            IF EXISTS (
                SELECT 1 FROM audit_events a
                JOIN incidents i ON i.id = a.incident_id
                WHERE a.incident_id IS NOT NULL
                  AND (a.target_id IS NULL OR a.target_id <> i.target_id)
            ) THEN RAISE EXCEPTION 'Phase 2.1 aborted: audit event incident target mismatch exists'; END IF;

            IF EXISTS (
                SELECT 1 FROM incidents
                WHERE window_end IS NOT NULL AND window_end < window_start
            ) THEN RAISE EXCEPTION 'Phase 2.1 aborted: incident window_end precedes window_start'; END IF;
        END $$;
        """
    )


def upgrade() -> None:
    _assert_no_legacy_inconsistencies()

    op.add_column("hypotheses", sa.Column("target_id", sa.UUID(), nullable=True))
    op.add_column("evidence", sa.Column("target_id", sa.UUID(), nullable=True))
    op.execute("UPDATE hypotheses h SET target_id = i.target_id FROM incidents i WHERE i.id = h.incident_id")
    op.execute("UPDATE evidence e SET target_id = i.target_id FROM incidents i WHERE i.id = e.incident_id")
    op.alter_column("hypotheses", "target_id", nullable=False)
    op.alter_column("evidence", "target_id", nullable=False)

    op.create_unique_constraint("uq_services_id_target_id", "services", ["id", "target_id"])
    op.create_unique_constraint("uq_telemetry_events_id_target_id", "telemetry_events", ["id", "target_id"])
    op.create_unique_constraint("uq_incidents_id_target_id", "incidents", ["id", "target_id"])
    op.create_unique_constraint("uq_hypotheses_id_incident_id", "hypotheses", ["id", "incident_id"])
    op.create_unique_constraint("uq_hypotheses_id_target_id", "hypotheses", ["id", "target_id"])
    op.create_unique_constraint("uq_reports_id_incident_id", "reports", ["id", "incident_id"])

    op.drop_constraint("fk_telemetry_events_service_id_services", "telemetry_events", type_="foreignkey")
    op.drop_constraint("fk_dependency_edges_source_service_id_services", "dependency_edges", type_="foreignkey")
    op.drop_constraint("fk_dependency_edges_destination_service_id_services", "dependency_edges", type_="foreignkey")
    op.drop_constraint("fk_hypotheses_incident_id_incidents", "hypotheses", type_="foreignkey")
    op.drop_constraint("fk_hypotheses_suspected_service_id_services", "hypotheses", type_="foreignkey")
    op.drop_constraint("fk_evidence_incident_id_incidents", "evidence", type_="foreignkey")
    op.drop_constraint("fk_evidence_hypothesis_id_hypotheses", "evidence", type_="foreignkey")
    op.drop_constraint("fk_evidence_telemetry_event_id_telemetry_events", "evidence", type_="foreignkey")
    op.drop_constraint("fk_reports_selected_hypothesis_id_hypotheses", "reports", type_="foreignkey")
    op.drop_constraint("fk_audit_events_incident_id_incidents", "audit_events", type_="foreignkey")
    op.drop_constraint("fk_approval_decisions_report_id_reports", "approval_decisions", type_="foreignkey")

    op.create_foreign_key("fk_telemetry_events_service_target_consistent", "telemetry_events", "services", ["service_id", "target_id"], ["id", "target_id"], ondelete="SET NULL (service_id)")
    op.create_foreign_key("fk_dependency_edges_source_service_target_consistent", "dependency_edges", "services", ["source_service_id", "target_id"], ["id", "target_id"], ondelete="CASCADE")
    op.create_foreign_key("fk_dependency_edges_destination_service_target_consistent", "dependency_edges", "services", ["destination_service_id", "target_id"], ["id", "target_id"], ondelete="CASCADE")
    op.create_foreign_key("fk_hypotheses_incident_target_consistent", "hypotheses", "incidents", ["incident_id", "target_id"], ["id", "target_id"], ondelete="CASCADE")
    op.create_foreign_key("fk_hypotheses_suspected_service_target_consistent", "hypotheses", "services", ["suspected_service_id", "target_id"], ["id", "target_id"], ondelete="SET NULL (suspected_service_id)")
    op.create_foreign_key("fk_evidence_incident_target_consistent", "evidence", "incidents", ["incident_id", "target_id"], ["id", "target_id"], ondelete="CASCADE")
    op.create_foreign_key("fk_evidence_hypothesis_incident_consistent", "evidence", "hypotheses", ["hypothesis_id", "incident_id"], ["id", "incident_id"], ondelete="SET NULL (hypothesis_id)")
    op.create_foreign_key("fk_evidence_telemetry_target_consistent", "evidence", "telemetry_events", ["telemetry_event_id", "target_id"], ["id", "target_id"], ondelete="RESTRICT")
    op.create_foreign_key("fk_reports_selected_hypothesis_incident_consistent", "reports", "hypotheses", ["selected_hypothesis_id", "incident_id"], ["id", "incident_id"], ondelete="SET NULL (selected_hypothesis_id)")
    op.create_foreign_key("fk_audit_events_incident_target_consistent", "audit_events", "incidents", ["incident_id", "target_id"], ["id", "target_id"], ondelete="SET NULL (incident_id)")
    op.create_foreign_key("fk_approval_decisions_report_incident_consistent", "approval_decisions", "reports", ["report_id", "incident_id"], ["id", "incident_id"], ondelete="SET NULL (report_id)")

    op.create_check_constraint("valid_window", "incidents", "window_end IS NULL OR window_end >= window_start")
    op.create_check_constraint("incident_requires_target", "audit_events", "incident_id IS NULL OR target_id IS NOT NULL")
    op.create_index("ix_hypotheses_target_id", "hypotheses", ["target_id"])
    op.create_index("ix_evidence_target_id", "evidence", ["target_id"])


def downgrade() -> None:
    op.drop_index("ix_evidence_target_id", table_name="evidence")
    op.drop_index("ix_hypotheses_target_id", table_name="hypotheses")
    op.drop_constraint("incident_requires_target", "audit_events", type_="check")
    op.drop_constraint("valid_window", "incidents", type_="check")
    for table, name in (
        ("approval_decisions", "fk_approval_decisions_report_incident_consistent"),
        ("audit_events", "fk_audit_events_incident_target_consistent"),
        ("reports", "fk_reports_selected_hypothesis_incident_consistent"),
        ("evidence", "fk_evidence_telemetry_target_consistent"),
        ("evidence", "fk_evidence_hypothesis_incident_consistent"),
        ("evidence", "fk_evidence_incident_target_consistent"),
        ("hypotheses", "fk_hypotheses_suspected_service_target_consistent"),
        ("hypotheses", "fk_hypotheses_incident_target_consistent"),
        ("dependency_edges", "fk_dependency_edges_destination_service_target_consistent"),
        ("dependency_edges", "fk_dependency_edges_source_service_target_consistent"),
        ("telemetry_events", "fk_telemetry_events_service_target_consistent"),
    ):
        op.drop_constraint(name, table, type_="foreignkey")

    op.create_foreign_key("fk_telemetry_events_service_id_services", "telemetry_events", "services", ["service_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_dependency_edges_source_service_id_services", "dependency_edges", "services", ["source_service_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key("fk_dependency_edges_destination_service_id_services", "dependency_edges", "services", ["destination_service_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key("fk_hypotheses_incident_id_incidents", "hypotheses", "incidents", ["incident_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key("fk_hypotheses_suspected_service_id_services", "hypotheses", "services", ["suspected_service_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_evidence_incident_id_incidents", "evidence", "incidents", ["incident_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key("fk_evidence_hypothesis_id_hypotheses", "evidence", "hypotheses", ["hypothesis_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_evidence_telemetry_event_id_telemetry_events", "evidence", "telemetry_events", ["telemetry_event_id"], ["id"], ondelete="RESTRICT")
    op.create_foreign_key("fk_reports_selected_hypothesis_id_hypotheses", "reports", "hypotheses", ["selected_hypothesis_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_audit_events_incident_id_incidents", "audit_events", "incidents", ["incident_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_approval_decisions_report_id_reports", "approval_decisions", "reports", ["report_id"], ["id"], ondelete="SET NULL")

    op.drop_constraint("uq_reports_id_incident_id", "reports", type_="unique")
    op.drop_constraint("uq_hypotheses_id_target_id", "hypotheses", type_="unique")
    op.drop_constraint("uq_hypotheses_id_incident_id", "hypotheses", type_="unique")
    op.drop_constraint("uq_incidents_id_target_id", "incidents", type_="unique")
    op.drop_constraint("uq_telemetry_events_id_target_id", "telemetry_events", type_="unique")
    op.drop_constraint("uq_services_id_target_id", "services", type_="unique")
    op.drop_column("evidence", "target_id")
    op.drop_column("hypotheses", "target_id")
