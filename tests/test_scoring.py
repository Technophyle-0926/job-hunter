# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
from datetime import date

from jobhunter.features import gigs, jobs


def job(**kw):
    base = dict(title="Flutter Developer", company="Some Startup Pvt Ltd", location="Mumbai, India",
                description="We need flutter, dart, getx, firebase, rest api experience. 1-3 years.",
                date_posted=None, site="naukri", url="https://example.com/j")
    base.update(kw)
    return base


def test_flutter_title_scores_well(sam_cfg):
    score, tier, reasons = jobs.score_job(job(), sam_cfg)
    assert score is not None and score >= 40
    assert any("Flutter title" in r for r in reasons)


def test_unrelated_title_filtered(sam_cfg):
    score, _, reasons = jobs.score_job(job(title="Accountant"), sam_cfg)
    assert score is None


def test_too_many_years_filtered(sam_cfg):
    score, _, reasons = jobs.score_job(job(description="Minimum 8+ years of experience in flutter."), sam_cfg)
    assert score is None and "yrs" in reasons[0]


def test_required_years():
    assert jobs.required_years({"description": "3-5 years of experience"}) == 3
    assert jobs.required_years({"description": "no requirement"}) is None


def test_next_weekend():
    assert gigs.next_weekend(date(2026, 12, 4)) == (date(2026, 12, 5), date(2026, 12, 6))   # Friday
    assert gigs.next_weekend(date(2026, 12, 5))[0] == date(2026, 12, 5)                      # Saturday
    assert gigs.next_weekend(date(2026, 12, 6))[0] == date(2026, 12, 12)                     # Sunday -> next


def test_gig_scoring(sam_cfg):
    good = dict(title="Fix Flutter app bug in GetX screen", description="Small flutter fix, firebase login issue.",
                skills="Flutter, Dart", kind="fixed", usd_min=50, usd_max=150, bids=5, platform="freelancer")
    bad = dict(title="Write SEO blog articles", description="Content writing", skills="Writing", kind="fixed",
               usd_min=20, usd_max=50, bids=10, platform="freelancer")
    s_good, _ = gigs.score_gig(good, sam_cfg)
    s_bad, _ = gigs.score_gig(bad, sam_cfg)
    assert s_good is not None and (s_bad is None or s_good > s_bad)
