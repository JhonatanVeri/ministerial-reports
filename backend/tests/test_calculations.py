from app.services.calculations import ManualLine, SummaryInput, build_summary, percent_amount


def test_percent_amount_rounds_down_like_the_official_sheet():
    assert percent_amount(6_110_700, 1000, 1000) == 611_000
    assert percent_amount(6_110_700, 100, 100) == 61_100


def test_percent_amount_without_rounding_is_exact():
    assert percent_amount(6_110_700, 1000) == 611_070


def test_percent_amount_handles_empty_inputs():
    assert percent_amount(0, 1000, 1000) == 0
    assert percent_amount(-5, 1000) == 0
    assert percent_amount(1_000_000, 0) == 0


def october_sample() -> SummaryInput:
    """Numbers taken from the client's October example (a fictional church)."""
    return SummaryInput(
        tithes=5_285_000,
        offerings=825_700,
        special_sunday_offering=0,
        previous_balance=3_533_300,
        donors_total=5_285_000,
        various_offerings=825_700,
        district_bp=1000,
        district_round=1000,
        finca_bp=100,
        finca_round=100,
        manual_lines=[
            ManualLine("Pastor salary", 1_750_900, False),
            ManualLine("Pastor emolument", 1_000_000, False),
            ManualLine("Social security", 975_000, True),
            ManualLine("Missionary offering", 30_000, True),
            ManualLine("Phone calls", 37_500, False),
            ManualLine("Taxis and buses", 355_000, False),
            ManualLine("Cultural activities", 30_000, False),
            ManualLine("Ecclesial emolument", 120_000, False),
            ManualLine("Electricity", 80_300, False),
            ManualLine("Cleaning service", 16_500, False),
            ManualLine("Internet", 65_000, False),
        ],
    )


def test_summary_reproduces_the_client_sample():
    summary = build_summary(october_sample())
    assert summary.total_entries == 6_110_700
    assert summary.district == 611_000
    assert summary.finca == 61_100
    assert summary.total_expenses == 5_132_300
    assert summary.cash_balance == 4_511_700  # same balance the client's sheet produces
    assert summary.is_consistent


def test_summary_money_to_send():
    summary = build_summary(october_sample())
    names = [line.name for line in summary.to_send]
    assert names == [
        "Porcentaje Distrito",
        "Fondo E. Finca",
        "Social security",
        "Missionary offering",
    ]
    assert summary.total_to_send == 611_000 + 61_100 + 975_000 + 30_000


def test_summary_flags_donor_mismatch():
    data = october_sample()
    data.donors_total -= 50_000
    summary = build_summary(data)
    assert not summary.tithes_match
    assert summary.offerings_match
    assert not summary.is_consistent


def test_special_sunday_offering_counts_as_offering():
    data = october_sample()
    data.special_sunday_offering = 100_000
    data.various_offerings += 100_000
    summary = build_summary(data)
    assert summary.offerings == 925_700
    assert summary.offerings_match


def test_percent_rubro_is_computed_and_sent_when_flagged():
    data = october_sample()
    data.percent_rubros = [
        ("r1", "Zonal fund", 200, 0, True),
        ("r2", "Internal fund", 100, 0, False),
    ]
    summary = build_summary(data)
    assert [line.amount for line in summary.percent_lines] == [122_214, 61_107]
    assert "Zonal fund" in [line.name for line in summary.to_send]
    assert "Internal fund" not in [line.name for line in summary.to_send]
    assert summary.total_expenses == 5_132_300 + 122_214 + 61_107
