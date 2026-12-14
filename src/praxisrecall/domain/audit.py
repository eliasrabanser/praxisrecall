"""
Actions recorded in the access protocol (NFA-03, US-19).

Besides every access to a patient record, the protocol records logins
and logouts, so that unauthorized access attempts become visible. It
also records backups and restores, which copy or replace all patient
data at once (NFA-17).
"""

from enum import StrEnum


class AccessAction(StrEnum):
    """Recorded action; the label is shown in the access protocol."""

    LOGIN = "login"
    LOGIN_FAILED = "login_failed"
    ACCOUNT_LOCKED = "account_locked"
    LOGOUT = "logout"
    SESSION_EXPIRED = "session_expired"
    # Name of an action, not a secret.
    PASSWORD_CHANGED = "password_changed"  # noqa: S105
    PATIENT_VIEWED = "patient_viewed"
    VIEWED_OVERVIEW = "viewed_overview"
    VIEWED_DIAGNOSES = "viewed_diagnoses"
    VIEWED_MEDICATION = "viewed_medication"
    VIEWED_VITALS = "viewed_vitals"
    VIEWED_ANAMNESIS = "viewed_anamnesis"
    VIEWED_VACCINATIONS = "viewed_vaccinations"
    VIEWED_EXAMS = "viewed_exams"
    VIEWED_ALLERGIES = "viewed_allergies"
    VIEWED_MASTER_DATA = "viewed_master_data"
    VIEWED_HISTORY = "viewed_history"
    VIEWED_APPOINTMENTS = "viewed_appointments"
    PATIENT_CREATED = "patient_created"
    PATIENT_UPDATED = "patient_updated"
    CONSENT_CHANGED = "consent_changed"
    ENTRY_CREATED = "entry_created"
    ENTRY_UPDATED = "entry_updated"
    RECORD_EXPORTED = "record_exported"
    MEDICATION_PLAN_CREATED = "medication_plan_created"
    APPOINTMENT_CREATED = "appointment_created"
    APPOINTMENT_CANCELLED = "appointment_cancelled"
    APPOINTMENT_COMPLETED = "appointment_completed"
    VIEWED_DUE_LIST = "viewed_due_list"
    BACKUP_CREATED = "backup_created"
    BACKUP_RESTORED = "backup_restored"

    @property
    def label(self) -> str:
        """Return the German name of the action."""
        return _LABELS[self]


_LABELS = {
    AccessAction.LOGIN: "Anmeldung",
    AccessAction.LOGIN_FAILED: "Anmeldung fehlgeschlagen",
    AccessAction.ACCOUNT_LOCKED: "Konto gesperrt",
    AccessAction.LOGOUT: "Abmeldung",
    AccessAction.SESSION_EXPIRED: "Sitzung abgelaufen",
    AccessAction.PASSWORD_CHANGED: "Passwort geändert",
    AccessAction.PATIENT_VIEWED: "Akte geöffnet",
    AccessAction.VIEWED_OVERVIEW: "Akte geöffnet: Übersicht",
    AccessAction.VIEWED_DIAGNOSES: "Akte geöffnet: Diagnosen",
    AccessAction.VIEWED_MEDICATION: "Akte geöffnet: Medikation",
    AccessAction.VIEWED_VITALS: "Akte geöffnet: Vitalwerte",
    AccessAction.VIEWED_ANAMNESIS: "Akte geöffnet: Anamnese",
    AccessAction.VIEWED_VACCINATIONS: "Akte geöffnet: Impfungen",
    AccessAction.VIEWED_EXAMS: "Akte geöffnet: Vorsorge",
    AccessAction.VIEWED_ALLERGIES: "Akte geöffnet: Allergien",
    AccessAction.VIEWED_MASTER_DATA: "Akte geöffnet: Stammdaten",
    AccessAction.VIEWED_HISTORY: "Akte geöffnet: Änderungshistorie",
    AccessAction.VIEWED_APPOINTMENTS: "Akte geöffnet: Termine",
    AccessAction.PATIENT_CREATED: "Patient:in angelegt",
    AccessAction.PATIENT_UPDATED: "Stammdaten geändert",
    AccessAction.CONSENT_CHANGED: "Einwilligung geändert",
    AccessAction.ENTRY_CREATED: "Akteneintrag angelegt",
    AccessAction.ENTRY_UPDATED: "Akteneintrag geändert",
    AccessAction.RECORD_EXPORTED: "Akte exportiert",
    AccessAction.MEDICATION_PLAN_CREATED: "Medikationsplan erstellt",
    AccessAction.APPOINTMENT_CREATED: "Termin angelegt",
    AccessAction.APPOINTMENT_CANCELLED: "Termin abgesagt",
    AccessAction.APPOINTMENT_COMPLETED: "Termin abgeschlossen",
    AccessAction.VIEWED_DUE_LIST: "Fälligkeitsübersicht geöffnet",
    AccessAction.BACKUP_CREATED: "Datensicherung erstellt",
    AccessAction.BACKUP_RESTORED: "Datensicherung wiederhergestellt",
}


#: Actions that record the opening of a register of a record (Ä-14).
#: PATIENT_VIEWED stems from entries written before registers were
#: distinguished.
RECORD_VIEWS = frozenset(
    {
        AccessAction.PATIENT_VIEWED,
        AccessAction.VIEWED_OVERVIEW,
        AccessAction.VIEWED_DIAGNOSES,
        AccessAction.VIEWED_MEDICATION,
        AccessAction.VIEWED_VITALS,
        AccessAction.VIEWED_ANAMNESIS,
        AccessAction.VIEWED_VACCINATIONS,
        AccessAction.VIEWED_EXAMS,
        AccessAction.VIEWED_ALLERGIES,
        AccessAction.VIEWED_MASTER_DATA,
        AccessAction.VIEWED_HISTORY,
        AccessAction.VIEWED_APPOINTMENTS,
    }
)
