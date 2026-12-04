# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Countries: which job boards to search, the Indeed/Glassdoor country, default locations and how salary
is written. India is the default; every profile can choose another in Settings (`profile.region`).

Salary values stay in `profile.current_ctc_lpa` / `expected_ctc_lpa` for every region (older profiles keep
working); the number is read in the region's unit: lakhs per year in India, thousands per year elsewhere.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

DEFAULT = "IN"


@dataclass(frozen=True)
class Region:
    code: str
    name: str
    indeed_country: str | None      # python-jobspy country name; None = search LinkedIn only
    sites: tuple[str, ...]
    currency: str
    phone_prefix: str = ""
    lakhs: bool = False             # salary written in lakhs per year (LPA)

    @property
    def salary_unit(self) -> str:
        return "LPA" if self.lakhs else f"k {self.currency}/year"

    @property
    def salary_hint(self) -> str:
        return "lakhs per year, e.g. 6.5" if self.lakhs else f"thousands of {self.currency} per year, e.g. 85"


REGIONS: dict[str, Region] = {r.code: r for r in (
    Region("IN", "India", "india", ("linkedin", "indeed", "naukri", "glassdoor"), "INR", "+91", lakhs=True),
    Region("US", "United States", "usa", ("linkedin", "indeed", "glassdoor", "zip_recruiter"), "USD", "+1"),
    Region("GB", "United Kingdom", "uk", ("linkedin", "indeed", "glassdoor"), "GBP", "+44"),
    Region("CA", "Canada", "canada", ("linkedin", "indeed", "glassdoor", "zip_recruiter"), "CAD", "+1"),
    Region("AU", "Australia", "australia", ("linkedin", "indeed", "glassdoor", "seek"), "AUD", "+61"),
    Region("NZ", "New Zealand", "new zealand", ("linkedin", "indeed", "seek"), "NZD", "+64"),
    Region("DE", "Germany", "germany", ("linkedin", "indeed", "glassdoor"), "EUR", "+49"),
    Region("NL", "Netherlands", "netherlands", ("linkedin", "indeed", "glassdoor"), "EUR", "+31"),
    Region("IE", "Ireland", "ireland", ("linkedin", "indeed", "glassdoor"), "EUR", "+353"),
    Region("SG", "Singapore", "singapore", ("linkedin", "indeed", "glassdoor"), "SGD", "+65"),
    Region("AE", "United Arab Emirates", "united arab emirates", ("linkedin", "indeed", "bayt"), "AED", "+971"),
    Region("SA", "Saudi Arabia", "saudi arabia", ("linkedin", "indeed", "bayt"), "SAR", "+966"),
)}

ALIASES = {"usa": "US", "united states of america": "US", "uk": "GB", "england": "GB", "uae": "AE", "dubai": "AE",
           "abu dhabi": "AE", "bangalore": "IN", "bengaluru": "IN", "mumbai": "IN", "pune": "IN", "delhi": "IN",
           "hyderabad": "IN", "chennai": "IN", "london": "GB", "toronto": "CA", "sydney": "AU", "melbourne": "AU",
           "berlin": "DE", "munich": "DE", "amsterdam": "NL", "dublin": "IE", "riyadh": "SA"}


def other(country: str) -> Region:
    """A country not in the list: LinkedIn plus Indeed if the scraper knows the country."""
    known = _jobspy_country(country)
    return Region("XX", country.strip().title(), known, ("linkedin", "indeed") if known else ("linkedin",), "USD")


def _jobspy_country(name: str) -> str | None:
    try:
        from jobspy.model import Country
        c = Country(name.strip().lower())
        return c.value if c else None
    except Exception:
        return None


def get(code: str | None, country: str | None = None) -> Region:
    code = (code or DEFAULT).upper()
    if code in REGIONS:
        return REGIONS[code]
    return other(country or code)


def of(cfg: dict) -> Region:
    p = cfg.get("profile", {}) or {}
    return get(p.get("region"), p.get("country"))


def defaults(r: Region) -> dict:
    """The settings layer a region adds between config.yaml and the profile's own profile.yaml."""
    search = {"sites": list(r.sites), "locations": [r.name], "remote_locations": [r.name, "Worldwide"]}
    if r.indeed_country:
        search["country_indeed"] = r.indeed_country
    return {"search": search}


def salary_text(value, cfg: dict) -> str:
    if value in (None, ""):
        return ""
    r = of(cfg)
    return f"{value} LPA" if r.lakhs else f"{value}k {r.currency} per year"


def guess(location: str = "", phone: str = "") -> str:
    """Best guess of the region code from a resume's phone number and location. Defaults to India."""
    digits = re.sub(r"[^\d+]", "", phone or "")
    if digits.startswith("+"):
        for r in sorted(REGIONS.values(), key=lambda r: -len(r.phone_prefix)):
            if r.phone_prefix and digits.startswith(r.phone_prefix):
                if r.phone_prefix == "+1":
                    return "CA" if "canada" in (location or "").lower() else "US"
                return r.code
    low = (location or "").lower()
    for r in REGIONS.values():
        if r.name.lower() in low:
            return r.code
    for word, code in ALIASES.items():
        if re.search(rf"\b{re.escape(word)}\b", low):
            return code
    return DEFAULT
