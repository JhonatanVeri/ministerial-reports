from datetime import date

from app.services import official_report

SUMMARY = {
    "district": 100, "finca": 10, "percent_lines": [], "tithes": 0, "offerings": 0,
    "total_entries": 0, "total_expenses": 110, "cash_balance": 0, "members_total": 0,
    "donors_total": 0, "total_to_send": 150,
    "to_send": [
        {"name": "Porcentaje Distrito", "amount": 100},
        {"name": "Fondo E. Finca", "amount": 10},
        {"name": "Ofrenda misionera", "amount": 20},
        {"name": "Ofrenda misionera zonal", "amount": 20},
    ],
}  # fmt: skip


def document(donors: int) -> dict:
    counts = (
        "converts reinstated integrated transferred retired baptized_water baptized_spirit "
        "divine_healing lay_members deaths adherents active_members inactive_members"
    )
    return {
        **dict.fromkeys(counts.split(), 0),
        "pastor_name": "Ejemplo", "place": "", "services": [], "expenses": [], "averages": {},
        "special_sunday_offering": 0, "various_offerings": 0, "previous_balance": 0,
        "donors": [{"full_name": "Ejemplo", "document_id": "1", "amount": 1}] * donors,
    }  # fmt: skip


def pages(pdf: bytes) -> int:
    return pdf.count(b"/Type /Page\n")


def test_the_three_official_documents_and_a_long_donor_list():
    month = date(2026, 10, 1)
    assert pages(official_report.build_pdf("La laguna", month, document(0), SUMMARY)) == 3
    assert pages(official_report.build_pdf("La laguna", month, document(60), SUMMARY)) == 4


def test_money_to_send_goes_to_the_printed_lines():
    named, others = official_report.send_lines(SUMMARY)
    assert named == [100, 10, 20, None, None]
    assert others == [("Ofrenda misionera zonal", 20)]
