"""
Permission matrix of PraxisRecall (requirements document, table 7).

The server checks every request against this matrix (NFA-02). The
administration manages the system without access to patient data.
"""

from enum import StrEnum

from praxisrecall.domain.roles import Role


class Permission(StrEnum):
    """Permission for one area of the application (rows of table 7)."""

    #: Read master data and consents of patients.
    PATIENT_READ = "patient_read"
    #: Change master data and consents, create patients.
    PATIENT_WRITE = "patient_write"
    #: Read medical entries of a record.
    MEDICAL_READ = "medical_read"
    #: Change allergies, diagnoses, medication and screenings.
    MEDICAL_WRITE = "medical_write"
    #: Change vaccinations and vital signs.
    VACCINATION_VITALS_WRITE = "vaccination_vitals_write"
    #: Record and correct smoking and alcohol; medical assistants ask
    #: for them as well, e.g. when preparing a check-up (US-24, Ä-37).
    RISK_FACTOR_WRITE = "risk_factor_write"
    #: Record, correct and lift the family history; like the risk
    #: factors it is asked for when preparing a check-up (US-25, Ä-38).
    FAMILY_HISTORY_WRITE = "family_history_write"
    #: Read calendar, appointments and office hours.
    CALENDAR_READ = "calendar_read"
    #: Change calendar, appointments and office hours.
    CALENDAR_WRITE = "calendar_write"
    #: Use the overview of due measures.
    DUE_LIST = "due_list"
    #: Read the change history of entries.
    HISTORY_READ = "history_read"
    #: Export a patient record.
    RECORD_EXPORT = "record_export"
    #: Print the medication plan of a person; it shows only the current
    #: medication, which medical assistants read anyway (US-26, Ä-35).
    MEDICATION_PLAN = "medication_plan"
    #: Read and change user accounts.
    USER_ADMINISTRATION = "user_administration"
    #: Read and change recall rules.
    RULE_ADMINISTRATION = "rule_administration"
    #: Create and restore backups.
    BACKUP = "backup"
    #: Read the access protocol.
    ACCESS_LOG_READ = "access_log_read"
    #: Read technical information about the installation; contains no
    #: patient data (addition to table 7).
    SYSTEM_STATUS = "system_status"


_CLINICAL_STAFF = frozenset(
    {
        Permission.PATIENT_READ,
        Permission.PATIENT_WRITE,
        Permission.MEDICAL_READ,
        Permission.VACCINATION_VITALS_WRITE,
        Permission.RISK_FACTOR_WRITE,
        Permission.FAMILY_HISTORY_WRITE,
        Permission.CALENDAR_READ,
        Permission.CALENDAR_WRITE,
        Permission.DUE_LIST,
        Permission.MEDICATION_PLAN,
    }
)

#: Permissions per role according to table 7.
ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.DOCTOR: _CLINICAL_STAFF
    | {
        Permission.MEDICAL_WRITE,
        Permission.HISTORY_READ,
        Permission.RECORD_EXPORT,
    },
    Role.MEDICAL_ASSISTANT: _CLINICAL_STAFF,
    Role.ADMINISTRATION: frozenset(
        {
            Permission.USER_ADMINISTRATION,
            Permission.RULE_ADMINISTRATION,
            Permission.BACKUP,
            Permission.ACCESS_LOG_READ,
            Permission.SYSTEM_STATUS,
        }
    ),
}


def has_permission(role: Role, permission: Permission) -> bool:
    """
    Check whether a role has a permission (NFA-02).

    input arguments:
    - role: role of the user account
    - permission: required permission
    dependencies:
    - ROLE_PERMISSIONS
    output arguments:
    True if the role has the permission, otherwise False
    """
    return permission in ROLE_PERMISSIONS[role]
