"""Truthful first-response measurement for staff-attested enquiry actions.

We do not infer real contact from an enquiry's status, last-contact field,
email submission outcome or a draft message. Only an audited "contacted"
action created by staff can count as a first recorded response.
"""
from datetime import timedelta
from statistics import median

from django.db.models import Min, Q
from django.utils import timezone


RESPONSE_WINDOW = timedelta(hours=48)


def first_response_summary(enquiries, *, as_of=None):
    """Cohort-based response metrics; safe for an admin page or private CSV.

    Enquiries is a bounded queryset (e.g. received during the selected month).
    Outcomes use the current audit log at report generation time, not a
    historical snapshot. Counts are submissions, not unique people.
    """
    now = as_of or timezone.now()
    rows = list(
        enquiries.annotate(
            first_audited_contact=Min(
                "staff_actions__occurred_at",
                filter=Q(staff_actions__action="contacted"),
            ),
        )
        .values("pk", "received_at", "first_audited_contact")
        .order_by("received_at", "pk")
    )
    recorded = 0
    within_48h = 0
    matured = 0
    matured_within_48h = 0
    no_recorded_contact_over_48h = 0
    invalid_timing = 0
    elapsed_hours = []
    for row in rows:
        received = row["received_at"]
        first = row["first_audited_contact"]
        age = now - received
        is_matured = age >= RESPONSE_WINDOW
        if is_matured:
            matured += 1
        # Ignore inconsistent future/negative audit timestamps; never count
        # them as a fast response or report fabricated elapsed hours.
        if first is not None and (first < received or first > now):
            first = None
            invalid_timing += 1
        if first is not None:
            recorded += 1
            hours = (first - received).total_seconds() / 3600
            elapsed_hours.append(hours)
            if hours <= 48:
                within_48h += 1
                if is_matured:
                    matured_within_48h += 1
        elif is_matured:
            no_recorded_contact_over_48h += 1

    total = len(rows)
    median_hours = round(median(elapsed_hours), 1) if elapsed_hours else None
    return {
        "enquiries": total,
        "first_contact_recorded": recorded,
        "without_audited_contact": total - recorded,
        "without_contact_over_48h": no_recorded_contact_over_48h,
        "within_48h": within_48h,
        "matured_48h": matured,
        "matured_within_48h": matured_within_48h,
        "matured_48h_pct": (
            round(matured_within_48h * 100 / matured, 1)
            if matured else None
        ),
        "median_recorded_response_hours": median_hours,
        "invalid_timing": invalid_timing,
    }
