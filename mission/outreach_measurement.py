"""Aggregated, privacy-safe reporting for outreach tags on submitted enquiries.

A visitor or editor can set a tag; it is not independently verified proof
of the acquisition channel. Only existing enquiry records are counted.
"""
from django.db.models import Count, Q


def campaign_response_summary(enquiries, *, limit=12):
    tagged = enquiries.exclude(outreach_campaign="")
    grouped = (
        tagged.values("outreach_campaign")
        .annotate(
            enquiries=Count("pk"),
            partnership=Count("pk", filter=Q(kind="partnership")),
            volunteer=Count("pk", filter=Q(kind="volunteer")),
            contact=Count("pk", filter=Q(kind="contact")),
            partnerships_marked_established=Count(
                "pk", filter=Q(kind="partnership", stage="won")
            ),
        )
        .order_by("-enquiries", "outreach_campaign")
    )
    rows = list(grouped[:limit] if limit is not None else grouped)
    tagged_total = tagged.count()
    return {
        "rows": rows,
        "tagged_enquiries": tagged_total,
        "untagged_enquiries": enquiries.filter(outreach_campaign="").count(),
        "other_tagged_enquiries": tagged_total - sum(
            row["enquiries"] for row in rows
        ),
        "limit": limit,
    }
