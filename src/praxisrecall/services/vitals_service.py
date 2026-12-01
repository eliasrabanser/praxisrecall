"""
Vital signs of the medical record (US-09, D05).

Height, weight and blood pressure are stored per measurement; the body
mass index and the marks outside the reference ranges are derived when
reading (GR-11, GR-29).
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from praxisrecall.domain.audit import AccessAction
from praxisrecall.domain.clock import local_to_utc, to_local
from praxisrecall.domain.errors import ValidationError
from praxisrecall.domain.vitals import (
    age_at,
    blood_pressure_flag,
    bmi_flag,
    body_mass_index,
    check_vitals,
    latest_height,
)
from praxisrecall.persistence.models import Patient, VitalSign
from praxisrecall.persistence.versioning import ensure_version
from praxisrecall.services.record_base import (
    RecordServiceBase,
    Register,
    snapshot,
)

#: Kind of entry in the change history.
ENTITY_VITAL_SIGN = "vital_sign"


@dataclass(frozen=True)
class VitalView:
    """
    Measurement as shown in the record (US-09).

    attributes:
    - id: primary key
    - measured_at: point in time of the measurement (UTC)
    - height_cm, weight_kg, systolic, diastolic: measured values
    - bmi: body mass index (GR-11), or None
    - bmi_flag: mark of the BMI (GR-29), or None
    - pressure_flag: mark of the blood pressure (GR-29), or None
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    measured_at: datetime
    height_cm: float | None
    weight_kg: float | None
    systolic: int | None
    diastolic: int | None
    bmi: Decimal | None
    bmi_flag: str | None
    pressure_flag: str | None
    version: int


def vital_views(patient: Patient) -> list[VitalView]:
    """
    Derive BMI and marks for all measurements of a patient.

    input arguments:
    - patient: stored patient with vital signs
    dependencies:
    - latest_height, body_mass_index, bmi_flag, blood_pressure_flag
    output arguments:
    Views of the measurements, newest first (list)
    """
    heights = [
        (entry.measured_at, entry.height_cm) for entry in patient.vital_signs
    ]
    views = []
    for entry in patient.vital_signs:
        height = latest_height(heights, entry.measured_at)
        bmi = body_mass_index(entry.weight_kg, height)
        age = age_at(patient.birth_date, to_local(entry.measured_at).date())
        views.append(
            VitalView(
                id=entry.id,
                measured_at=entry.measured_at,
                height_cm=entry.height_cm,
                weight_kg=entry.weight_kg,
                systolic=entry.systolic,
                diastolic=entry.diastolic,
                bmi=bmi,
                bmi_flag=bmi_flag(bmi, age),
                pressure_flag=blood_pressure_flag(
                    entry.systolic, entry.diastolic
                ),
                version=entry.version,
            )
        )
    return sorted(views, key=lambda view: view.measured_at, reverse=True)


@dataclass(frozen=True)
class LatestVitals:
    """
    Latest available value of every vital sign (overview, US-05, Ä-15).

    The values may come from different measurements; each view carries
    its own point in time. The BMI belongs to the latest measurement
    with weight and known height (GR-11).

    attributes:
    - height: measurement with the latest height, or None
    - weight: measurement with the latest weight, or None
    - bmi: measurement with the latest BMI, or None
    - blood_pressure: measurement with the latest blood pressure, or
      None
    """

    height: VitalView | None
    weight: VitalView | None
    bmi: VitalView | None
    blood_pressure: VitalView | None

    @property
    def empty(self) -> bool:
        """Return True if no vital sign has been recorded."""
        return (
            self.height is None
            and self.weight is None
            and (self.blood_pressure is None)
        )


def latest_vitals(views: list[VitalView]) -> LatestVitals:
    """
    Pick the latest value of every vital sign.

    input arguments:
    - views: measurements, newest first (vital_views)
    dependencies:
    - none
    output arguments:
    Latest values with their measurements (LatestVitals)
    """

    def latest(present) -> VitalView | None:
        return next((view for view in views if present(view)), None)

    return LatestVitals(
        height=latest(lambda view: view.height_cm is not None),
        weight=latest(lambda view: view.weight_kg is not None),
        bmi=latest(lambda view: view.bmi is not None),
        blood_pressure=latest(lambda view: view.systolic is not None),
    )


class VitalsService(RecordServiceBase):
    """Use cases of the register of vital signs."""

    def register(self, user_id: int, patient_id: int) -> Register:
        """
        Open the register of vital signs (US-09).

        input arguments:
        - user_id: person opening the record
        - patient_id: primary key of the patient
        dependencies:
        - _open, _header, vital_views
        output arguments:
        Register with all measurements, newest first; raises
        NotFoundError
        """
        with self._database.unit_of_work(write=True) as uow:
            patient = self._open(
                uow.session, user_id, patient_id, AccessAction.VIEWED_VITALS
            )
            return Register(
                header=self._header(patient),
                current=vital_views(patient),
                earlier=[],
            )

    def measurement(self, patient_id: int, entry_id: int) -> VitalSign:
        """
        Load one measurement for the edit form.

        input arguments:
        - patient_id: primary key of the patient
        - entry_id: primary key of the measurement
        dependencies:
        - _entry
        output arguments:
        Detached copy of the stored measurement; raises NotFoundError
        """
        with self._database.unit_of_work() as uow:
            entry = self._entry(uow.session, VitalSign, patient_id, entry_id)
            uow.session.expunge(entry)
            return entry

    def _apply(self, entry: VitalSign, entered: dict[str, str]) -> None:
        """
        Check the form values and copy them into a measurement.

        input arguments:
        - entry: new or stored measurement
        - entered: form values of the measurement
        dependencies:
        - check_vitals, local_to_utc
        output arguments:
        none; raises ValidationError
        """
        data, errors = check_vitals(entered, self.now_local())
        if errors:
            raise ValidationError(errors)
        entry.measured_at = local_to_utc(data.measured_at)
        entry.height_cm = data.height_cm
        entry.weight_kg = data.weight_kg
        entry.systolic = data.systolic
        entry.diastolic = data.diastolic

    def create(
        self, user_id: int, patient_id: int, entered: dict[str, str]
    ) -> None:
        """
        Record a measurement (US-09).

        input arguments:
        - user_id: person recording the measurement
        - patient_id: primary key of the patient
        - entered: form values of the measurement
        dependencies:
        - _apply, _record
        output arguments:
        none; raises NotFoundError or ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            self._patient(uow.session, patient_id)
            entry = VitalSign(patient_id=patient_id)
            self._apply(entry, entered)
            uow.session.add(entry)
            uow.session.flush()
            self._record(uow.session, user_id, ENTITY_VITAL_SIGN, entry, None)

    def update(
        self,
        user_id: int,
        patient_id: int,
        entry_id: int,
        expected_version: int,
        entered: dict[str, str],
    ) -> None:
        """
        Correct a measurement (GR-07, GR-08).

        input arguments:
        - user_id: person correcting the measurement
        - patient_id: primary key of the patient
        - entry_id: primary key of the measurement
        - expected_version: version the form was opened with
        - entered: form values of the measurement
        dependencies:
        - ensure_version, _apply, _record
        output arguments:
        none; raises NotFoundError, ConcurrentModificationError or
        ValidationError
        """
        with self._database.unit_of_work(write=True) as uow:
            entry = self._entry(uow.session, VitalSign, patient_id, entry_id)
            ensure_version(entry, expected_version)
            before = snapshot(entry)
            self._apply(entry, entered)
            if snapshot(entry) != before:
                uow.session.flush()
                self._record(
                    uow.session, user_id, ENTITY_VITAL_SIGN, entry, before
                )
