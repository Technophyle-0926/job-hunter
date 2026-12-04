# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Rule-based resume parser: turns extracted lines into resume.json without any AI.

It recognises common section headings, contact details, date ranges, bullets, skills lines and degrees.
It won't be perfect on every layout; the review step in `jh resume convert` is where you fix the rest.
"""
from __future__ import annotations

import re

from .extract import Line

# ------------------------------------------------------------------ vocab
SECTIONS = {
    "summary": ["summary", "professional summary", "profile", "profile summary", "about me", "about", "objective",
                "career objective", "career summary", "professional profile", "overview", "personal statement",
                "executive summary", "introduction"],
    "experience": ["experience", "work experience", "professional experience", "employment", "employment history",
                   "work history", "career history", "internships", "internship", "internship experience",
                   "relevant experience", "industry experience", "experience and projects", "professional background",
                   "positions held"],
    "projects": ["projects", "personal projects", "academic projects", "key projects", "open source",
                 "open source and personal projects", "side projects", "portfolio", "selected projects",
                 "notable projects", "project work", "projects undertaken"],
    "skills": ["skills", "technical skills", "key skills", "core skills", "core competencies", "competencies",
               "technologies", "tech stack", "tools", "tools and technologies", "skills and tools", "areas of expertise",
               "expertise", "technical expertise", "skill set", "skillset", "it skills", "technical proficiency",
               "skills and abilities", "software skills", "professional skills"],
    "education": ["education", "academic background", "academics", "qualifications", "educational qualifications",
                  "academic qualifications", "education and certification", "education and certifications",
                  "education and training", "educational background", "academic details", "scholastic profile"],
    "certifications": ["certifications", "certificates", "certification", "licenses and certifications",
                       "licences and certifications", "courses", "training", "certifications and courses",
                       "courses and certifications", "professional development", "trainings"],
    "awards": ["awards", "achievements", "honors", "honours", "accomplishments", "awards and achievements",
               "honors and awards", "awards and recognition", "key achievements"],
    "languages": ["languages", "languages known", "language proficiency", "spoken languages"],
    "contact": ["contact", "contact information", "contact details", "contact me", "personal details",
                "personal information"],
    "ignore": ["hobbies", "interests", "hobbies and interests", "references", "declaration", "personal data", "extracurricular activities", "extra curricular activities",
               "volunteer", "volunteering", "volunteer experience", "publications", "strengths",
               "references available upon request"],
}


def _key(s: str) -> str:
    s = s.lower().replace("&", " and ")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]+", " ", s)).strip()


HEADINGS = {_key(v): k for k, vs in SECTIONS.items() for v in vs}

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
DATE = rf"(?:{MONTH}\s*,?\s*'?\d{{2,4}}|\d{{1,2}}\s*[/.-]\s*\d{{4}}|(?:19|20)\d{{2}})"
END = rf"(?:{DATE}|present|current(?:ly)?|now|till\s+date|to\s+date|ongoing|today|date)"
RANGE = re.compile(rf"({DATE})\s*(?:-|–|—|to|until|till|~|→)\s*({END})", re.I)
SINGLE_YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")

ROLE_WORDS = ("developer", "engineer", "manager", "analyst", "intern", "designer", "consultant", "lead", "specialist",
              "officer", "associate", "executive", "architect", "scientist", "administrator", "coordinator", "assistant",
              "tester", "programmer", "trainee", "head", "director", "founder", "co-founder", "freelance", "freelancer",
              "teacher", "lecturer", "professor", "researcher", "accountant", "advisor", "technician", "representative",
              "sde", "qa", "devops", "president", "chief", "owner", "member", "volunteer", "tutor", "fellow", "contractor")
COMPANY_WORDS = ("pvt", "private", "ltd", "limited", "inc", "llc", "llp", "gmbh", "corp", "corporation", "company",
                 "technologies", "technology", "solutions", "labs", "systems", "software", "services", "group", "bank",
                 "studio", "studios", "consulting", "consultancy", "infotech", "infosystems", "digital", "ventures",
                 "media", "networks", "enterprises", "industries", "global", "international", "foundation", "agency")
LOC_WORDS = {"remote", "hybrid", "onsite", "on-site", "wfh", "work from home"}
COUNTRIES = {"india", "usa", "united states", "us", "uk", "united kingdom", "canada", "australia", "germany", "france",
             "netherlands", "singapore", "uae", "united arab emirates", "dubai", "saudi arabia", "ksa", "qatar", "japan",
             "ireland", "new zealand", "sweden", "spain", "italy", "poland", "switzerland", "malaysia", "indonesia",
             "philippines", "vietnam", "bangladesh", "pakistan", "sri lanka", "nepal", "kenya", "nigeria", "egypt",
             "south africa", "brazil", "mexico", "china", "hong kong", "korea", "south korea", "israel", "turkey"}
CITIES = {"mumbai", "pune", "bangalore", "bengaluru", "hyderabad", "chennai", "delhi", "new delhi", "noida", "gurgaon",
          "gurugram", "kolkata", "ahmedabad", "jaipur", "indore", "chandigarh", "kochi", "trivandrum", "thane",
          "navi mumbai", "surat", "vadodara", "nagpur", "lucknow", "bhopal", "coimbatore", "mysore", "goa", "rajkot",
          "london", "new york", "san francisco", "seattle", "austin", "boston", "chicago", "toronto", "vancouver",
          "berlin", "munich", "amsterdam", "paris", "dublin", "singapore", "sydney", "melbourne", "dubai", "abu dhabi",
          "riyadh", "jeddah", "doha", "tokyo", "bangkok", "kuala lumpur", "jakarta", "manila", "karachi", "lahore",
          "dhaka", "colombo", "kathmandu", "nairobi", "lagos", "cairo", "cape town", "zurich", "stockholm", "madrid"}
DEGREE = re.compile(
    r"\b(b\.?\s?tech|b\.?\s?e\b|b\.?\s?sc|bsc|bachelor|m\.?\s?tech|m\.?\s?sc|msc|master|mba|bba|bca|mca|b\.?\s?com|m\.?\s?com|"
    r"ph\.?\s?d|doctorate|diploma|hsc|ssc|higher secondary|secondary school|senior secondary|class\s*(x|xii|10|12)|"
    r"\b(10|12)th\b|intermediate|high school|b\.?\s?a\b|m\.?\s?a\b|associate degree|a\.?a\.?s|b\.?arch|m\.?arch|"
    r"llb|mbbs|b\.?pharm|m\.?pharm|pgdm|post graduate|postgraduate|graduation|undergraduate|matriculation)", re.I)
SCHOOL = re.compile(r"\b(university|college|institute|school|academy|iit|nit|iiit|bits|polytechnic|vidyalaya|"
                    r"vidyapeeth|campus|faculty)\b", re.I)
GRADE = re.compile(r"(\b[A-F][+-]?\s+grade\b|\bgrade\s*[:\-]?\s*[A-F][+-]?(?![a-z])|(?:c?gpa|cpi|sgpa|grade|percentage|score|marks)\s*[:\-]?\s*[\d.]+\s*(?:/\s*[\d.]+)?\s*%?|"
                   r"[\d.]{2,5}\s*%|first class(?: with distinction)?|distinction|honou?rs)", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL = re.compile(r"(?<![@\w.])((?:[Hh][Tt][Tt][Pp][Ss]?://)?(?:www\.)?(?:[a-z0-9-]+\.)+(?:com|dev|io|me|in|app|net|org|tech|site|xyz|co|ai|page|link)"
                 r"(?![A-Za-z])(?:/[^\s|,;)]*)?)")
SEPS = re.compile(r"\s*(?:\t|\|| • | · |·| — | – | - |,|@| at )\s*")


# ------------------------------------------------------------------ helpers
def heading_of(line: Line) -> tuple[str | None, str]:
    """(section, inline content after the heading) if this line is a section heading."""
    t = line.text.strip()
    if line.bullet or len(t) > 60:
        return None, ""
    head, _, rest = t.partition(":")
    k = _key(head)
    if k in HEADINGS and len(k.split()) <= 6:
        looks = line.bold or line.heading_hint or t.isupper() or head.strip().istitle() or len(k.split()) <= 3
        if looks:
            return HEADINGS[k], rest.strip()
    return None, ""


def norm_date(s: str) -> str:
    s = s.strip().strip(".,")
    low = s.lower()
    if re.match(r"^(present|current(ly)?|now|till\s+date|to\s+date|ongoing|today|date)$", low):
        return "Present"
    m = re.match(rf"^({MONTH})\s*,?\s*'?(\d{{2,4}})$", low)
    if m:
        mon = m.group(1)[:3].title()
        y = m.group(2)
        y = ("20" + y) if len(y) == 2 else y
        return f"{mon} {y}"
    m = re.match(r"^(\d{1,2})\s*[/.-]\s*(\d{4})$", low)
    if m and 1 <= int(m.group(1)) <= 12:
        return f"{list(MONTHS)[int(m.group(1)) - 1].title()} {m.group(2)}"
    return s


def ym(s: str) -> str | None:
    """'Mar 2025' -> '2025-03' (for experience_start)."""
    m = re.match(r"^([A-Za-z]{3}) (\d{4})$", s or "")
    if m and m.group(1).lower() in MONTHS:
        return f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}"
    m = re.match(r"^(\d{4})$", s or "")
    return f"{m.group(1)}-01" if m else None


def is_location(seg: str) -> bool:
    k = _key(seg)
    if not k or len(k.split()) > 5:
        return False
    if k in LOC_WORDS or k in COUNTRIES or k in CITIES:
        return True
    parts = [_key(p) for p in seg.split(",")]
    return any(p in COUNTRIES or p in CITIES or p in LOC_WORDS for p in parts)


def has_role(seg: str) -> bool:
    words = set(_key(seg).split())
    return any(w in words for w in ROLE_WORDS) or "full stack" in seg.lower()


STRONG_COMPANY = {"pvt", "private", "ltd", "limited", "inc", "llc", "llp", "gmbh", "corp", "corporation", "plc"}


def has_company(seg: str) -> bool:
    """Company-ish name. 'Software Engineer' is a role, so role words win unless there's a legal suffix."""
    words = set(_key(seg).split())
    if words & STRONG_COMPANY:
        return True
    return any(w in words for w in COMPANY_WORDS) and not has_role(seg)


def clean_url(u: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", u.strip().rstrip("/.,;"))


# ------------------------------------------------------------------ contact & header
def find_contact(text: str, region: str = "IN") -> dict:
    c = {"email": "", "phone": "", "linkedin": "", "github": "", "portfolio": "", "location": ""}
    m = EMAIL.search(text)
    if m:
        c["email"] = m.group(0).rstrip(".")
    try:
        import phonenumbers

        for match in phonenumbers.PhoneNumberMatcher(text, region):
            c["phone"] = match.raw_string.strip()
            break
    except Exception:
        pass
    if not c["phone"]:
        m = re.search(r"(?<!\d)(\+?\d[\d\s().-]{8,15}\d)(?!\d)", text)
        if m and len(re.sub(r"\D", "", m.group(1))) >= 10 and not RANGE.search(m.group(1)):
            c["phone"] = m.group(1).strip()
    email_domain = c["email"].split("@")[-1].lower() if c["email"] else "§"
    for u in URL.findall(EMAIL.sub(" ", text)):
        cu = clean_url(u)
        low = cu.lower()
        if low.startswith(email_domain) or low in ("gmail.com", "outlook.com", "yahoo.com", "hotmail.com"):
            continue
        if "linkedin.com" in low and not c["linkedin"]:
            c["linkedin"] = cu
        elif "github.com" in low and not c["github"]:
            c["github"] = cu
        elif not c["portfolio"] and "linkedin.com" not in low and "github.com" not in low and "." in low and len(low) > 5:
            c["portfolio"] = cu
    return c


def find_location(lines: list[Line]) -> str:
    for l in lines:
        for seg in re.split(r"\s*(?:\t|\||•|·| — | – )\s*", l.text):
            seg = seg.strip()
            seg = re.sub(r"[\s,-]*\b\d{5,6}\b\s*$", "", seg)
            if not seg or "@" in seg or URL.search(seg) or len(re.sub(r"\D", "", seg)) >= 6:
                continue
            if is_location(seg):
                return seg.strip(" ,")
    return ""


# ------------------------------------------------------------------ section splitting
def split_sections(lines: list[Line]) -> tuple[list[Line], dict[str, list[Line]], list[str]]:
    header, sections, order, dropped = [], {}, [], []
    current = None
    for l in lines:
        sec, inline = heading_of(l)
        if sec and inline and current in ("skills", "summary", "experience", "projects") and not l.text.split(":")[0].isupper():
            sec = None
        if sec:
            current = sec
            if sec == "ignore":
                dropped.append(l.text.strip(": "))
            sections.setdefault(sec, [])
            order.append(sec)
            if inline:
                sections[sec].append(Line(text=inline, size=l.size, x0=l.x0, wraps=l.wraps))
            continue
        if current is None:
            header.append(l)
        else:
            sections[current].append(l)
    return header, sections, dropped


LABEL_LINE = re.compile(r"^[A-Z][\w &/+.()-]{1,32}:\s+\S")


def _wrapped(prev: Line, l: Line) -> bool:
    """True when l's first word wouldn't have fitted at the end of prev, i.e. prev was wrapped."""
    right = prev.extra.get("right")
    if not right or not prev.x1:
        return False
    first = (l.text.split() or [""])[0]
    needed = (len(first) + 1) * 0.55 * l.size + 2
    return right - prev.x1 < needed


def join_wrapped(lines: list[Line]) -> list[Line]:
    """Joins lines that are the visual continuation of the previous bullet or paragraph."""
    out: list[Line] = []
    for l in lines:
        if out and l.wraps and not l.bold and heading_of(l)[0] is None and not LABEL_LINE.match(l.text):
            prev = out[-1]
            if prev.x1:   # PDF
                if l.bullet and not l.extra.get("indent_bullet"):   # a marked bullet always starts a new item
                    continues = False
                elif "\t" in prev.text and not prev.bullet:
                    continues = "\t" not in l.text and l.x0 > prev.x0 + 15 and _wrapped(prev, l)
                elif prev.bullet:
                    continues = abs(l.x0 - prev.text_x0) <= 4 and _wrapped(prev, l)
                else:
                    continues = not l.bullet and abs(l.x0 - prev.x0) <= 4 and _wrapped(prev, l) and not RANGE.search(l.text)
            else:          # Word / plain text
                continues = not l.bullet and prev.wraps and l.text[:1].islower() and not prev.bold
            if continues and l.size <= prev.size + 0.5:
                joiner = "" if prev.text.endswith("-") else " "
                prev.text = prev.text + joiner + l.text
                prev.x1 = l.x1
                continue
        out.append(Line(**{**l.__dict__, "extra": dict(l.extra)}))
    return out


# ------------------------------------------------------------------ experience
def parse_header_segments(text: str) -> dict:
    """'Backend Developer, Acme Corp\tPune · Mar 2025 to Present' -> parts."""
    out = {"role": "", "company": "", "location": "", "start": "", "end": ""}
    m = RANGE.search(text)
    if m:
        out["start"], out["end"] = norm_date(m.group(1)), norm_date(m.group(2))
        text = (text[:m.start()] + " \t " + text[m.end():])
    segs = [_unwrap(s) for s in SEPS.split(text) if s and _unwrap(s)]
    # re-join "City, Country"
    merged = []
    for s in segs:
        if merged and _key(s) in COUNTRIES and (is_location(merged[-1]) or _key(merged[-1]) in CITIES or len(merged[-1].split()) <= 2) \
                and not has_role(merged[-1]) and not has_company(merged[-1]):
            merged[-1] = f"{merged[-1]}, {s}"
        else:
            merged.append(s)
    rest = []
    for s in merged:
        if not out["location"] and is_location(s) and not has_company(s) and not has_role(s):
            out["location"] = s
        else:
            rest.append(s)
    for s in rest:
        if not out["role"] and has_role(s) and not has_company(s):
            out["role"] = s
    for s in rest:
        if s != out["role"] and not out["company"]:
            out["company"] = s
    if not out["role"]:
        for s in rest:
            if s != out["company"]:
                out["role"] = s
                break
    return out


def _unwrap(s: str) -> str:
    s = s.strip(" []")
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1]
    elif s.count("(") > s.count(")"):
        s += ")"
    elif s.count(")") > s.count("(") and s.endswith(")"):
        s = s[:-1]
    return s.strip()


def _new_job() -> dict:
    return {"company": "", "role": "", "location": "", "start": "", "end": "", "bullets": [], "projects": []}


def _is_head(l: Line) -> bool:
    if l.bullet:
        return False
    if RANGE.search(l.text) or l.bold or re.match(r"^[^|]{1,50}\s\|\s", l.text):
        return True
    return len(l.text) <= 70


def parse_experience(lines: list[Line]) -> list[dict]:
    """Jobs start at a line with a date range; header lines just before it belong to that job.
    A short line under a job that already has its role and company is a project sub-heading."""
    jobs: list[dict] = []
    job, pending = None, []
    heads = [_is_head(l) for l in lines]
    for i, l in enumerate(lines):
        if not heads[i]:  # bullet or description paragraph
            if job is None:
                job = _new_job(); jobs.append(job)
                for p in pending:
                    _fill_header(job, p)
                pending = []
            (job["projects"][-1]["bullets"] if job["projects"] else job["bullets"]).append(l.text)
            continue
        if RANGE.search(l.text):
            job = _new_job(); jobs.append(job)
            for p in pending:
                _fill_header(job, p)
            pending = []
            _fill_header(job, l.text)
            continue
        # header-ish line without dates: is a date line coming within the next two header lines?
        ahead = []
        for j in range(i + 1, min(i + 3, len(lines))):
            if not heads[j]:
                break
            ahead.append(lines[j])
        if any(RANGE.search(a.text) for a in ahead):
            pending.append(l.text)
        elif job is None:
            job = _new_job(); jobs.append(job)
            _fill_header(job, l.text)
        elif not (job["role"] and job["company"]) and not job["bullets"] and not job["projects"]:
            _fill_header(job, l.text)
        else:
            parts = re.split(r"\s*(?:\||–|—|\t)\s*|:\s+", l.text, maxsplit=1)
            job["projects"].append({"name": parts[0].strip(), "tagline": parts[1].strip() if len(parts) > 1 else "",
                                    "tags": [], "bullets": []})
    for j in jobs:
        keep = []
        for p in j["projects"]:
            if p["bullets"]:
                keep.append(p)
            else:  # a lone line under a job: keep its text as a bullet rather than lose it
                j["bullets"].append(": ".join(x for x in (p["name"], p["tagline"]) if x))
        j["projects"] = keep
    return [j for j in jobs if j["role"] or j["company"] or j["bullets"] or j["projects"]]


def _fill_header(job: dict, text: str) -> None:
    parts = parse_header_segments(text)
    for k, v in parts.items():
        if v and not job[k]:
            job[k] = v


# ------------------------------------------------------------------ other sections
def parse_projects(lines: list[Line]) -> list[dict]:
    items: list[dict] = []
    sizes = [l.size for l in lines]
    head_size = max((l.size for l in lines if (l.bold or " | " in l.text) and not l.bullet), default=None)
    size_mode = head_size is not None and sum(1 for x in sizes if x < head_size - 0.4) >= 2
    for l in lines:
        t = l.text.strip()
        tech = re.match(r"^(tech(?:nologies)?|stack|tools|built with|tech stack)\s*[:\-]\s*(.+)$", t, re.I)
        if tech and items:
            items[-1]["tags"] = [x.strip() for x in re.split(r"[,|/·]", tech.group(2)) if x.strip()][:8]
            continue
        if size_mode:
            starts_item = l.size >= head_size - 0.4 and not l.bullet
        else:
            named = re.match(r"^[^:–|]{2,50}?\s*(?:\([^)]*\))?\s*(?:[:|–—]|\s-\s)\s*\S", t)
            starts_item = (not l.bullet and (l.bold or bool(named) or len(t) <= 60)) or \
                          (l.bullet and (not items or bool(named)))
        if starts_item:
            name, desc = t, ""
            m = re.match(r"^(.{2,60}?)\s*(?:\(([^)]*)\))?\s*(?:[:|–—]|\s-\s)\s*(.+)$", t)
            if m:
                name, desc = m.group(1), m.group(3)
            link = ""
            u = URL.search(t)
            if u:
                link = clean_url(u.group(1))
                name = re.sub(r"\s*\(?\s*" + re.escape(u.group(1)) + r"\s*\)?", "", name).strip(" -|:")
                desc = re.sub(r"\s*\(?\s*" + re.escape(u.group(1)) + r"\s*\)?", " ", desc).strip()
            name = RANGE.sub("", name).strip(" -|,")
            items.append({"name": name, "link": link, "tags": [], "description": desc, "bullets": []})
            continue
        if not items:
            items.append({"name": "", "link": "", "tags": [], "description": "", "bullets": []})
        it = items[-1]
        u = URL.search(t)
        if u and not it["link"]:
            it["link"] = clean_url(u.group(1))
        if size_mode or (l.bullet and it["description"]):
            it["bullets"].append(t)
        else:
            it["description"] = f"{it['description']} {t}".strip()
    for it in items:
        it["description"] = re.sub(r"\s+", " ", it["description"]).strip()
    return [i for i in items if i["name"] or i["description"] or i["bullets"]]


def parse_skills(lines: list[Line]) -> list[list[str]]:
    rows, loose = [], []
    for l in lines:
        t = l.text.strip().strip("•").strip()
        if rows and not LABEL_LINE.match(t) and ":" not in t[:35] and (
                rows[-1][1].rstrip().endswith((",", "(", "&", "/")) or t[:1].islower() or t[:1] in "()"):
            rows[-1][1] = f"{rows[-1][1]} {t}".strip()
            continue
        if l.bold and len(t.split()) <= 4 and ":" not in t and "," not in t:
            continue  # a category title like "Mobile Development"
        m = re.match(r"^([A-Za-z][\w &/+.#()-]{1,40}?)\s*[:\-–]\s+(.+)$", t) or \
            re.match(r"^([A-Za-z][\w &/+.#()-]{1,30}?)\t+(.+)$", t)
        if m and len(m.group(1).split()) <= 5 and "," not in m.group(1):
            rows.append([m.group(1).strip(), re.sub(r"\s*\t\s*", ", ", m.group(2)).strip()])
        else:
            loose += [x.strip() for x in re.split(r"[,|\t•·;]", t) if x.strip()]
    if loose:
        rows.append(["Skills", ", ".join(dict.fromkeys(loose))])
    return rows


def parse_education(lines: list[Line]) -> tuple[list[dict], list[dict]]:
    entries: list[dict] = []
    certs: list[dict] = []
    chunks = [c.strip() for l in lines for c in re.split(r"\s+·\s+|\s+•\s+|\s{2,}·\s{2,}", l.text) if c.strip()]
    for t in chunks:
        t = re.sub(r"\(\s*((?:19|20)\d{2})\s*\)", r" \1", t).strip()
        if entries and (SINGLE_YEAR.fullmatch(t) or RANGE.fullmatch(t)) and not entries[-1]["year"]:
            r_ = RANGE.fullmatch(t)
            entries[-1]["year"] = SINGLE_YEAR.findall(t)[-1] if not (r_ and norm_date(r_.group(2)) == "Present") else f"{t}"
            continue
        if certs and SINGLE_YEAR.fullmatch(t) and not certs[-1]["year"]:
            certs[-1]["year"] = t
            continue
        deg, school = DEGREE.search(t), SCHOOL.search(t)
        if not deg and not school and not (entries and not entries[-1]["school"] and len(t.split()) <= 8):
            certs.append(cert_of(t)); continue
        if deg and (not entries or entries[-1]["degree"]):
            entries.append({"degree": "", "school": "", "year": "", "note": ""})
        elif school and entries and entries[-1]["school"] and not deg:
            entries.append({"degree": "", "school": "", "year": "", "note": ""})
        elif not entries:
            entries.append({"degree": "", "school": "", "year": "", "note": ""})
        e = entries[-1]
        g = GRADE.search(t)
        if g and not e["note"]:
            e["note"] = g.group(1).strip()
        r = RANGE.search(t)
        years = SINGLE_YEAR.findall(t)
        if r:
            e["year"] = norm_date(r.group(2)) if norm_date(r.group(2)) != "Present" else f"{norm_date(r.group(1))} to Present"
            e["year"] = re.sub(r"^[A-Za-z]{3} ", "", e["year"]) if re.match(r"^[A-Za-z]{3} \d{4}$", e["year"]) else e["year"]
        elif years and not e["year"]:
            e["year"] = years[-1]
        rest = RANGE.sub("", t)
        rest = GRADE.sub("", rest)
        for seg in [SINGLE_YEAR.sub("", s).strip(" ()") for s in SEPS.split(rest) if s and SINGLE_YEAR.sub("", s).strip(" ()")]:
            if SINGLE_YEAR.fullmatch(seg) or is_location(seg):
                continue
            if DEGREE.search(seg) and not e["degree"]:
                e["degree"] = seg
            elif SCHOOL.search(seg) and not e["school"]:
                e["school"] = seg
            elif not e["degree"] and not SCHOOL.search(seg) and len(seg) > 3:
                e["degree"] = seg
            elif not e["school"] and len(seg) > 3 and seg != e["degree"]:
                e["school"] = seg
            elif e["school"] and seg not in (e["degree"], e["school"]) and len(seg.split()) <= 2 and seg[:1].isupper() \
                    and not DEGREE.search(seg):
                e["school"] = f"{e['school']}, {seg}"
            elif e["degree"] and seg not in (e["degree"], e["school"]) and len(seg) > 3 and not e["note"]:
                if re.search(r"\b(in|of)\b", seg, re.I) and len(seg.split()) <= 6:
                    e["degree"] = f"{e['degree']}, {seg}" if not e["degree"].endswith(seg) else e["degree"]
    return [e for e in entries if e["degree"] or e["school"]], certs


def parse_certs(lines: list[Line]) -> list[dict]:
    certs: list[dict] = []
    for l in lines:
        t = l.text.strip()
        if certs and SINGLE_YEAR.fullmatch(t):
            if not certs[-1]["year"]:
                certs[-1]["year"] = t
            continue
        last = certs[-1] if certs else None
        if last and not l.bullet and not l.bold and (t[:1].islower() or len(t.split()) > 5 or GRADE.search(t)) \
                and not SINGLE_YEAR.search(t):
            g = GRADE.search(t)
            last["note"] = (g.group(1).strip() if g and len(t.split()) <= 6 else f"{last['note']} {t}".strip())
            continue
        if last and not l.bullet and not l.bold and not last["issuer"] and len(t.split()) <= 5 and not last["year"] \
                and not DEGREE.search(t):
            last["issuer"] = t
            continue
        certs.append(cert_of(t))
    return certs


def cert_of(t: str) -> dict:
    t = t.strip()
    year = ""
    ys = SINGLE_YEAR.findall(t)
    if ys:
        year = ys[-1]
        t = re.sub(rf"[\s(,|-]*{year}[)\s]*$", "", t).strip() or t
    note = ""
    g = GRADE.search(t)
    if g:
        note = g.group(1).strip()
        t = t.replace(g.group(1), "").strip(" ,-|()")
    parts = [p.strip() for p in re.split(r"\s*(?:\||–|—| - |,| by | from )\s*", t) if p.strip()]
    return {"name": parts[0] if parts else t, "issuer": parts[1] if len(parts) > 1 else "", "year": year, "note": note}


# ------------------------------------------------------------------ main
def parse(lines: list[Line], region: str = "IN") -> tuple[dict, list[str]]:
    """Returns (resume dict, notes for the review step)."""
    notes: list[str] = []
    lines = join_wrapped(lines)
    full_text = "\n".join(l.text for l in lines)
    header, sections, dropped = split_sections(lines)
    if not sections:
        notes.append("No section headings were recognised; everything needs a manual check.")

    contact = find_contact("\n".join(l.text for l in header) or full_text, region)
    if not contact["email"] or not contact["phone"]:
        more = find_contact(full_text, region)
        for k, v in more.items():
            if v and not contact[k]:
                contact[k] = v
    contact["location"] = find_location(header[:8]) or find_location(sections.get("contact", [])) or ""

    # name: biggest text near the top that isn't contact info
    def contactish(t):
        return bool(EMAIL.search(t) or URL.search(t) or len(re.sub(r"\D", "", t)) >= 7)
    cands = [l for l in header[:6] if not contactish(l.text) and 1 <= len(l.text.split()) <= 5 and re.search(r"[A-Za-z]", l.text)]
    name_line = max(cands, key=lambda l: (l.size, -header.index(l)), default=None) if cands else None
    name = re.sub(r"\s+", " ", name_line.text.replace("\t", " ")).strip() if name_line else ""
    if name.isupper():
        name = name.title()
    title = ""
    summary_bits = []
    if name_line:
        after = header[header.index(name_line) + 1:]
        for l in after:
            t = l.text.replace("\t", " ").strip()
            if contactish(t) or is_location(t):
                continue
            if not title and len(t.split()) <= 10 and len(t) <= 80:
                title = re.split(r"\s*[|•·]\s*", t)[0].strip()
                title = title.title() if title.isupper() and len(title) > 4 else title
            elif len(t) > 60:
                summary_bits.append(t)

    summary = " ".join(l.text for l in sections.get("summary", [])).strip() or " ".join(summary_bits)
    summary = re.sub(r"\s+", " ", summary)
    experience = parse_experience(sections.get("experience", []))
    projects = parse_projects(sections.get("projects", []))
    skills = parse_skills(sections.get("skills", []))
    education, certs_from_edu = parse_education(sections.get("education", []))
    certs = parse_certs(sections.get("certifications", [])) + certs_from_edu
    awards = [l.text for l in sections.get("awards", [])]
    languages = [x.strip() for l in sections.get("languages", []) for x in re.split(r"[,|•·;]", l.text) if x.strip()]

    if not title and experience:
        title = experience[0]["role"]
    dropped = [d for d in dropped if _key(d) not in SECTIONS["contact"]]
    if dropped:
        notes.append(f"Not included (no place in the template): {', '.join(dict.fromkeys(dropped))}.")
    for sec in ("experience", "skills", "education"):
        if sec not in sections:
            notes.append(f"No '{sec}' section heading found.")
    r = {"name": name, "title": title, "contact": contact, "summary": summary, "experience": experience,
         "projects": projects, "skills": skills, "education": education,
         "certifications": [c for c in certs if c["name"]], "awards": awards, "languages": languages}
    return r, notes
