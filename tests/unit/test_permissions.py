"""Tests of the permission matrix (requirements document, table 7)."""

import pytest

from praxisrecall.domain.permissions import (
    ROLE_PERMISSIONS,
    Permission,
    has_permission,
)
from praxisrecall.domain.roles import Role

DOCTOR = Role.DOCTOR
MFA = Role.MEDICAL_ASSISTANT
ADMIN = Role.ADMINISTRATION

#: Expected roles per permission, row by row from table 7.
MATRIX = {
    Permission.PATIENT_READ: {DOCTOR, MFA},
    Permission.PATIENT_WRITE: {DOCTOR, MFA},
    Permission.MEDICAL_READ: {DOCTOR, MFA},
    Permission.MEDICAL_WRITE: {DOCTOR},
    Permission.VACCINATION_VITALS_WRITE: {DOCTOR, MFA},
    Permission.RISK_FACTOR_WRITE: {DOCTOR, MFA},
    Permission.FAMILY_HISTORY_WRITE: {DOCTOR, MFA},
    Permission.CALENDAR_READ: {DOCTOR, MFA},
    Permission.CALENDAR_WRITE: {DOCTOR, MFA},
    Permission.DUE_LIST: {DOCTOR, MFA},
    Permission.HISTORY_READ: {DOCTOR},
    Permission.RECORD_EXPORT: {DOCTOR},
    Permission.MEDICATION_PLAN: {DOCTOR, MFA},
    Permission.USER_ADMINISTRATION: {ADMIN},
    Permission.RULE_ADMINISTRATION: {ADMIN},
    Permission.BACKUP: {ADMIN},
    Permission.ACCESS_LOG_READ: {ADMIN},
    Permission.SYSTEM_STATUS: {ADMIN},
}


@pytest.mark.parametrize("permission", list(Permission))
def test_permission_matches_table_7(permission):
    """Each permission belongs exactly to the roles of table 7."""
    granted = {role for role in Role if has_permission(role, permission)}
    assert granted == MATRIX[permission]


def test_administration_has_no_access_to_patient_data():
    """The administration sees no medical content (NFA-02, US-17)."""
    patient_data = {
        Permission.PATIENT_READ,
        Permission.MEDICAL_READ,
        Permission.RISK_FACTOR_WRITE,
        Permission.FAMILY_HISTORY_WRITE,
        Permission.HISTORY_READ,
        Permission.RECORD_EXPORT,
        Permission.MEDICATION_PLAN,
        Permission.DUE_LIST,
        Permission.CALENDAR_READ,
    }
    assert not patient_data & ROLE_PERMISSIONS[ADMIN]


def test_roles_have_german_labels():
    """Roles are shown with the names of the glossary."""
    assert [role.label for role in Role] == [
        "Ärzt:in",
        "MFA",
        "Administration",
    ]
