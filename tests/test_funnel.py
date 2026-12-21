from __future__ import annotations

import random

from ghosttraffic.journeys.funnel import synth_person


def test_person_is_deterministic_per_profile_id():
    a = synth_person("profile-abc-123", "Dallas", "US")
    b = synth_person("profile-abc-123", "Dallas", "US")
    assert a == b


def test_person_differs_across_profiles():
    a = synth_person("profile-abc-123", "Dallas", "US")
    b = synth_person("profile-xyz-999", "Dallas", "US")
    assert a != b


def test_phone_country_code_follows_geo():
    us = synth_person("p1", "Dallas", "US")
    gb = synth_person("p1", "London", "GB")
    de = synth_person("p1", "Berlin", "DE")
    assert us["phone"].startswith("+1")
    assert gb["phone"].startswith("+44")
    assert de["phone"].startswith("+49")


def test_email_looks_reasonable():
    p = synth_person("profile-abc-123", "Dallas", "US")
    assert "@" in p["email"]
    assert p["first_name"].lower() in p["email"].lower()
