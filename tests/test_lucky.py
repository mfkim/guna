"""Unit tests for Guna Lucky Studio (Saju, dream, and mood recommendations)."""

from datetime import date

import pytest

from lotto.recommend.lucky import (
    compute_saju_profile,
    generate_lucky_recommendations,
)


def test_compute_saju_profile_with_and_without_time() -> None:
    p_with_time = compute_saju_profile(date(1995, 7, 14), "14:35", calendar_type="solar")
    assert p_with_time.hour_pillar is not None
    assert sum(p_with_time.element_counts.values()) == 8
    assert p_with_time.dominant_element in p_with_time.element_counts
    assert p_with_time.balancing_element in p_with_time.element_counts
    assert len(p_with_time.lucky_digits) == 2
    assert "양력" in p_with_time.summary

    p_no_time = compute_saju_profile(date(1995, 7, 14), None, calendar_type="lunar")
    assert p_no_time.hour_pillar is None
    assert sum(p_no_time.element_counts.values()) == 6
    assert "음력" in p_no_time.summary

    # Known day pillar anchor: 1900-01-01 == 갑술
    anchor = compute_saju_profile(date(1900, 1, 1))
    assert anchor.day_pillar == "갑술"

    with pytest.raises(ValueError, match="HH:MM"):
        compute_saju_profile(date(1995, 7, 14), "25:99")


def test_lucky_saju_determinism_and_reroll() -> None:
    first = generate_lucky_recommendations(
        [],
        mode="saju",
        n_games=3,
        target_round=1255,
        reroll_nonce=0,
        birth_date=date(1993, 5, 21),
        birth_time="08:15",
    )
    again = generate_lucky_recommendations(
        [],
        mode="saju",
        n_games=3,
        target_round=1255,
        reroll_nonce=0,
        birth_date=date(1993, 5, 21),
        birth_time="08:15",
    )
    rerolled = generate_lucky_recommendations(
        [],
        mode="saju",
        n_games=3,
        target_round=1255,
        reroll_nonce=1,
        birth_date=date(1993, 5, 21),
        birth_time="08:15",
    )
    assert first == again
    assert [g.numbers for g in first.games] != [g.numbers for g in rerolled.games]
    assert first.saju_profile is not None
    assert len(first.games) == 3
    for game in first.games:
        assert len(game.numbers) == 6
        assert game.crowding_label in {"독식 유리", "보통", "인기 집중"}


def test_lucky_dream_and_mood_modes() -> None:
    # Preset keyword + text match (deduplicated)
    dream_preset = generate_lucky_recommendations(
        [],
        mode="dream",
        n_games=2,
        target_round=1255,
        dream_keywords=["pig"],
        dream_text="큰 돼지와 용이 보였어요",
    )
    assert "돼지" in dream_preset.headline
    assert "용" in dream_preset.headline
    assert len(dream_preset.games) == 2

    # Free-text dream without preset keyword
    dream_free = generate_lucky_recommendations(
        [],
        mode="dream",
        n_games=2,
        target_round=1255,
        dream_text="보라색 자전거를 타고 구름 위를 달렸다",
    )
    assert dream_free.headline == "나만의 꿈 해몽 번호"
    assert len(dream_free.anchor_numbers) >= 1

    # Mood preset with custom note
    mood_res = generate_lucky_recommendations(
        [],
        mode="mood",
        n_games=2,
        target_round=1255,
        mood="payday",
        mood_note="보너스 들어온 날",
    )
    assert "보너스 들어온 날" in mood_res.story
    assert mood_res.saju_profile is None


def test_lucky_validation_errors() -> None:
    with pytest.raises(ValueError, match="n_games"):
        generate_lucky_recommendations([], mode="saju", n_games=0)
    with pytest.raises(ValueError, match="reroll_nonce"):
        generate_lucky_recommendations([], mode="saju", reroll_nonce=-1)
    with pytest.raises(ValueError, match="birth_date"):
        generate_lucky_recommendations([], mode="saju", birth_date=None)
    with pytest.raises(ValueError, match="dream mode"):
        generate_lucky_recommendations([], mode="dream", dream_keywords=[], dream_text="   ")
    with pytest.raises(ValueError, match="Unknown mood"):
        generate_lucky_recommendations([], mode="mood", mood="nonexistent")
