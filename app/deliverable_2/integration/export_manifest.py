"""Byte-level binding for the two JSON downloads of a D2.6 assessment."""

from hashlib import sha256

MANIFEST_SCHEMA = "d26-assessment-export-manifest"


def digest(data):
    return sha256(data).hexdigest()


def export_manifest(run_id, profile_bytes, assessment_bytes, *, software_version=None):
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "version": 1,
        "assessment_run_id": run_id,
        "sha256": {
            "d26_profile": digest(profile_bytes),
            "d26_assessment": digest(assessment_bytes),
        },
    }
    if software_version is not None:
        manifest["declared_software_version"] = software_version
    return manifest
