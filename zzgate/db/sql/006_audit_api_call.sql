-- ZZGate Sprint 3.1 · audit event api.call
-- Extend zz.audit_log event_type CHECK to include api.call (tech doc §8 + Sprint 3 DoD).
-- Idempotent: drop + re-add named constraint.

ALTER TABLE zz.audit_log DROP CONSTRAINT IF EXISTS audit_log_event_type_check;

ALTER TABLE zz.audit_log
    ADD CONSTRAINT audit_log_event_type_check
    CHECK (event_type IN (
        'auth.ok', 'auth.fail', 'api.access', 'api.deny', 'api.call',
        'sync.start', 'sync.end', 'sync.fail',
        'ai.query', 'ai.alert', 'admin.change', 'secret.rotate'
    ));

COMMENT ON CONSTRAINT audit_log_event_type_check ON zz.audit_log IS
    'Audit event types; api.call added in Sprint 3 gateway';
