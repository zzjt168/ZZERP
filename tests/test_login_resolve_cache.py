"""登录热路径应走 login_choices 缓存，避免每次 new ErpStore。"""
from __future__ import annotations

import zezong.access as access


def test_match_login_choice_account_and_name() -> None:
    choices = [
        {
            "account": "19315214308",
            "name": "委外审计",
            "label": "委外审计",
            "value": "19315214308",
        },
        {
            "account": "ceshi",
            "name": "体验演示",
            "label": "体验演示",
            "value": "ceshi",
        },
    ]
    assert access._match_login_choice("19315214308", choices) == "委外审计"
    assert access._match_login_choice("委外审计", choices) == "委外审计"
    assert access._match_login_choice("ceshi", choices) == "体验演示"
    assert access._match_login_choice("nope", choices) is None


def test_resolve_and_known_users_use_cache(monkeypatch) -> None:
    sample = [
        {
            "account": "19315214308",
            "name": "委外审计",
            "label": "委外审计",
            "value": "19315214308",
        },
        {
            "account": "yunyingbu",
            "name": "唐冲",
            "label": "唐冲",
            "value": "yunyingbu",
        },
    ]
    calls = {"n": 0}

    def fake_login_choices(force_refresh: bool = False):
        calls["n"] += 1
        return sample

    monkeypatch.setattr(access, "login_choices", fake_login_choices)

    assert access.resolve_login_user("19315214308") == "委外审计"
    assert access.resolve_login_user("唐冲") == "唐冲"
    users = access.known_users()
    assert "委外审计" in users
    assert "唐冲" in users
    assert calls["n"] >= 2
