"""Illustrative uniform stirrup placement for shear-learning graphics.

NOT a construction reinforcement schedule. Each span is treated as one uniform
stirrup spacing zone. Supports, anchorage, bar cutoffs and frame details are
not designed here. The clear distance from a support center to the inner face
is an explicit user input, not an inferred physical support width.
"""
from dataclasses import dataclass
import math
from .shear import StirrupOption


@dataclass(frozen=True)
class SpanStirrupLayout:
    span_number: int
    length_ft: float
    face_offset_in: float
    designation: str
    legs: int
    spacing_limit_in: float
    actual_pitch_in: float
    positions_ft: tuple[float, ...]  # Local distance from left support center
    demand_kip: float
    capacity_kip: float

    @property
    def count(self) -> int:
        return len(self.positions_ft)

    @property
    def label(self) -> str:
        return f"{self.legs}-leg {self.designation} @ {self.spacing_limit_in:g} in max"


def illustrative_span_layout(span_number: int, length_ft: float, face_offset_in: float,
                             choice: StirrupOption, demand_kip: float) -> SpanStirrupLayout:
    """Evenly distribute a chosen stirrup set within the two inside support faces.

    The actual pitch is <= the selected nominal max spacing. First/last stirrups
    lie half a pitch from their respective inner support faces; this is an
    illustrative spacing convention, NOT an ACI anchorage/location approval.
    """
    if span_number < 1 or not (math.isfinite(length_ft) and length_ft > 0):
        raise ValueError("Span number and length must be positive.")
    if not math.isfinite(face_offset_in) or face_offset_in < 0:
        raise ValueError("Distance to support face must be nonnegative.")
    if not math.isfinite(demand_kip) or demand_kip < 0:
        raise ValueError("Factored shear demand must be nonnegative.")
    if choice.spacing <= 0 or choice.result.phi_vn + 1e-8 < demand_kip:
        raise ValueError("Selected stirrup option does not meet the stated demand.")
    inner_length = length_ft*12 - 2*face_offset_in
    if inner_length <= 0:
        raise ValueError("Support faces leave no available beam length.")
    number = max(1, math.ceil((inner_length - 1e-10) / choice.spacing))
    pitch = inner_length / number
    positions = tuple((face_offset_in + pitch*(i+.5))/12 for i in range(number))
    return SpanStirrupLayout(
        span_number, length_ft, face_offset_in, choice.bar, choice.legs,
        choice.spacing, pitch, positions, demand_kip, choice.result.phi_vn,
    )