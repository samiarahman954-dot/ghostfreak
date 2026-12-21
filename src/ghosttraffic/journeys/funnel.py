from __future__ import annotations

import random

from ghosttraffic.behavior.actor import Actor


# Lightweight Faker — no external dep. Pick deterministic-ish data from the
# profile when possible so the "person" persists across sessions.
FIRST_NAMES = (
    "Alex", "Jordan", "Taylor", "Morgan", "Casey", "Avery", "Riley", "Quinn",
    "Sam", "Jamie", "Cameron", "Reese", "Rowan", "Hayden", "Parker",
)
LAST_NAMES = (
    "Carter", "Reyes", "Nguyen", "Patel", "Kim", "Brown", "Rivera", "Harris",
    "Walker", "Clark", "Lewis", "Young", "Hill", "Scott", "Baker",
)
STREETS = ("Main St", "Oak Ave", "Maple Dr", "Cedar Ln", "Pine Rd", "Elm Ct")


def synth_person(profile_id: str, city: str, country: str,
                 rng: random.Random | None = None) -> dict:
    """Deterministic persona from profile id — same email every time the
    same profile visits the form, even across workers/machines."""
    r = rng or random.Random(profile_id)
    first = r.choice(FIRST_NAMES)
    last = r.choice(LAST_NAMES)
    tag = f"{profile_id[-6:]}" if len(profile_id) >= 6 else profile_id
    email = f"{first.lower()}.{last.lower()}{tag[-3:]}@mail.com"
    phone_cc = {"US": "+1", "GB": "+44", "CA": "+1", "AU": "+61", "DE": "+49"
                }.get(country.upper(), "+1")
    phone = f"{phone_cc}{r.randint(2, 9)}{r.randint(100, 999)}{r.randint(1000, 9999)}"
    return {
        "first_name": first,
        "last_name": last,
        "name": f"{first} {last}",
        "email": email,
        "phone": phone,
        "street": f"{r.randint(100, 9999)} {r.choice(STREETS)}",
        "city": city,
        "country": country,
        "zip": f"{r.randint(10000, 99999)}" if country.upper() == "US"
               else f"{r.randint(1000, 99999)}",
    }


async def run_funnel(actor: Actor, steps: list[dict],
                     rng: random.Random | None = None) -> list[str]:
    """Execute a campaign-defined funnel. Each step is a dict with `kind`:
        {"kind": "click",   "selector": "..."}
        {"kind": "fill",    "selector": "...", "field": "email"}
        {"kind": "scroll",  "px": 500}
        {"kind": "dwell",   "seconds": 4}
        {"kind": "video_play", "selector": "video"}
    Returns a list of labels for the trace recorder."""
    r = rng or random.Random()
    labels: list[str] = []
    person = synth_person(
        str(actor.profile.id),
        actor.profile.geo_city,
        actor.profile.geo_country,
        r,
    )

    for i, step in enumerate(steps):
        kind = step.get("kind")
        label = f"funnel.{i}.{kind}"
        try:
            if kind == "click":
                await actor.click_element(step["selector"])
            elif kind == "fill":
                field = step.get("field", "")
                value = step.get("value") or person.get(field) or ""
                await actor.type_into(step["selector"], str(value))
            elif kind == "scroll":
                await actor.scroll(float(step.get("px", 400)))
            elif kind == "dwell":
                await actor.read(float(step.get("seconds", 4)))
            elif kind == "video_play":
                sel = step.get("selector", "video")
                ok = await actor.click_element(sel)
                if ok:
                    await actor.read(float(step.get("seconds", 20)))
            else:
                label += ":unknown"
            labels.append(label)
        except Exception as e:
            labels.append(f"{label}:fail:{e!r}")
            break
    return labels
