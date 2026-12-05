"""Pure calculation rules (no database access) so they are easy to test.

Money is handled as whole Colombian pesos and percentages as basis points (1000 = 10.00 %),
which avoids floating point errors.
"""

from dataclasses import dataclass, field


def percent_amount(base: int, basis_points: int, round_to: int = 0) -> int:
    """`basis_points` of `base`, rounded DOWN to a multiple of `round_to` (0 = exact).

    Example from the official October sheet: 10 % of 6 110 700 is 611 070, written as 611 000.
    """
    if base <= 0 or basis_points <= 0:
        return 0
    amount = base * basis_points // 10_000
    if round_to > 1:
        amount = amount // round_to * round_to
    return amount


@dataclass
class PercentLine:
    name: str
    amount: int
    is_sent: bool
    rubro_id: str | None = None


@dataclass
class ManualLine:
    name: str
    amount: int
    is_sent: bool


@dataclass
class SummaryInput:
    tithes: int
    offerings: int  # offerings of the dated rows
    special_sunday_offering: int
    previous_balance: int
    donors_total: int
    various_offerings: int
    district_bp: int
    district_round: int
    finca_bp: int
    finca_round: int
    percent_rubros: list[tuple[str | None, str, int, int, bool]] = field(default_factory=list)
    manual_lines: list[ManualLine] = field(default_factory=list)
    active_members: int = 0
    inactive_members: int = 0


@dataclass
class Summary:
    tithes: int
    offerings: int
    total_entries: int
    district: int
    finca: int
    percent_lines: list[PercentLine]
    manual_expenses: int
    total_expenses: int
    cash_balance: int
    to_send: list[PercentLine]
    total_to_send: int
    donors_total: int
    tithes_match: bool
    offerings_match: bool
    members_total: int

    @property
    def is_consistent(self) -> bool:
        return self.tithes_match and self.offerings_match


def build_summary(data: SummaryInput) -> Summary:
    offerings = data.offerings + data.special_sunday_offering
    total_entries = data.tithes + offerings

    district = percent_amount(total_entries, data.district_bp, data.district_round)
    finca = percent_amount(total_entries, data.finca_bp, data.finca_round)
    percent_lines = [
        PercentLine(name, percent_amount(total_entries, bp, round_to), is_sent, rubro_id)
        for rubro_id, name, bp, round_to, is_sent in data.percent_rubros
    ]
    manual_expenses = sum(line.amount for line in data.manual_lines)
    total_expenses = district + finca + sum(line.amount for line in percent_lines) + manual_expenses

    to_send = [
        PercentLine("Porcentaje Distrito", district, True),
        PercentLine("Fondo E. Finca", finca, True),
    ]
    to_send += [line for line in percent_lines if line.is_sent]
    to_send += [PercentLine(m.name, m.amount, True) for m in data.manual_lines if m.is_sent]

    return Summary(
        tithes=data.tithes,
        offerings=offerings,
        total_entries=total_entries,
        district=district,
        finca=finca,
        percent_lines=percent_lines,
        manual_expenses=manual_expenses,
        total_expenses=total_expenses,
        cash_balance=data.previous_balance + total_entries - total_expenses,
        to_send=to_send,
        total_to_send=sum(line.amount for line in to_send),
        donors_total=data.donors_total,
        tithes_match=data.donors_total == data.tithes,
        offerings_match=data.various_offerings == offerings,
        # Pending client confirmation: the sample shows 81 for 60 active + 3 inactive.
        members_total=data.active_members + data.inactive_members,
    )
