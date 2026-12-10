# ColdVault Cluster Backup and Restore Runbook: Purpose. This runbook defines standard procedures for snapshotting, verifying, and restoring multi-node ColdVault relational storage clusters.

Nightly Snapshot Schedule. Automated full snapshots run daily at 02:00 UTC across all primary shards and upload compressed blocks to the regional object store.

Standard Restore Approval Policy. Restoring a production cluster from a verified snapshot requires approval from one on-call Site Reliability Engineer (SRE) logged in the change ticket.

WAL Replay Verification. After restoring base snapshot blocks, replay write-ahead log (WAL) segments sequentially and verify the checksum of the final transaction ID before opening client traffic.

Retention Window. Daily snapshots are retained for 30 days in hot object storage and archived to glacier-class storage for an additional 180 days.

Replica Re-seeding Order. Always bring up the primary leader node first, confirm read-only integrity checks pass, and then stream base snapshots to read replicas.

Network Bandwidth Cap. By default, snapshot restores throttle object-store downloads to 500 MB/s per node to avoid saturating shared top-of-rack switches.

Schema Version Compatibility. Target cluster binaries must match the major.minor version recorded in `snapshot_meta.json` before invoking `coldvault-restore`.

Encryption Key Retrieval. Decryption keys are fetched automatically from the regional KMS using the node's short-lived workload identity certificate.

Post-Restore Smoke Tests. Run `coldvault-verify --quick` to confirm row counts on system catalogs and verify query latency is under 20 ms on the canary table.

Monitoring Alerts During Restore. Silence only the `ReplicationLagHigh` alert for the duration of replica catch-up; keep disk-space and OOM alerts active.

Note on Ephemeral CI Clusters. Developer CI clusters run `coldvault-restore --skip-wal --no-approval` for synthetic fixtures. That shortcut is strictly confined to ephemeral CI sandboxes and does not waive SRE approval or WAL verification for production restores.

Point-in-Time Restore Dual-Approval Rule. Operational Override: Whenever a production restore targets a point-in-time timestamp more than 24 hours in the past (causing potential data loss of recent committed transactions), single-SRE approval is insufficient; written sign-off from BOTH the on-call SRE and the Data Engineering Manager is required before executing the restore.

Dedicated Recovery VLAN Bandwidth Override. Operational Override: When a cluster is restored onto an isolated disaster-recovery (DR) VLAN with no competing production traffic, operators must disable the 500 MB/s cap by passing `--bandwidth-limit=0` (unlimited) to meet the 45-minute RTO target.

Audit Log Archival. Export the full restore stdout log and ticket ID to `s3://audit-coldvault/restores/` within 24 hours of closing the incident.

Post-Incident Review. Any production restore triggers a blameless postmortem within three business days documenting root cause and total recovery duration.
