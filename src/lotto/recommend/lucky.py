"""Guna Lucky Studio: Saju (Five Elements), dream, and mood recommendations.

Every 6/45 ticket has identical 1/8,145,060 winning odds. Lucky Studio adds
entertaining thematic picks while cross-diagnosing every ticket with the
sales-normalized anti-crowding model.
"""

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal

import numpy as np

from lotto.db.models import DrawRow
from lotto.models import MAX_NUMBER, NUMBERS_PER_DRAW
from lotto.recommend.anticrowding import (
    combination_features,
    crowding_tier_label,
    explain_crowding,
    fit_crowding_model,
)

type LuckyMode = Literal["saju", "dream", "mood"]
type CalendarType = Literal["solar", "lunar"]

HEAVENLY_STEMS: tuple[str, ...] = ("갑", "을", "병", "정", "무", "기", "경", "신", "임", "계")
EARTHLY_BRANCHES: tuple[str, ...] = (
    "자",
    "축",
    "인",
    "묘",
    "진",
    "사",
    "오",
    "미",
    "신",
    "유",
    "술",
    "해",
)
STEM_ELEMENTS: tuple[str, ...] = ("목", "목", "화", "화", "토", "토", "금", "금", "수", "수")
BRANCH_ELEMENTS: tuple[str, ...] = (
    "수",
    "토",
    "목",
    "목",
    "토",
    "화",
    "화",
    "토",
    "금",
    "금",
    "토",
    "수",
)
ELEMENT_ORDER: tuple[str, ...] = ("목", "화", "토", "금", "수")
ELEMENT_DIGITS: dict[str, tuple[int, int]] = {
    "목": (3, 8),
    "화": (2, 7),
    "토": (5, 0),
    "금": (4, 9),
    "수": (1, 6),
}
ELEMENT_DESCRIPTIONS: dict[str, str] = {
    "목": "성장과 시작을 부르는 푸른 나무의 기운",
    "화": "열정과 추진력을 깨우는 따뜻한 불의 기운",
    "토": "중심과 안정을 잡아주는 든든한 흙의 기운",
    "금": "결단과 결실을 돕는 단단한 쇠의 기운",
    "수": "지혜와 흐름을 트여주는 맑은 물의 기운",
}

LUCKY_DISCLAIMER = (
    "재미와 테마를 담은 조합이며, 모든 로또 6/45 조합의 1등 당첨 확률은 "
    "1/8,145,060으로 동일합니다. "
    "구나의 독식 지수 진단으로 당첨 시 인기 패턴 중복 여부까지 함께 확인해 보세요."
)

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_JDN_1900_01_01 = 2_415_021
_DAY_PILLAR_1900_01_01 = 10  # 갑술


@dataclass(frozen=True, slots=True)
class DreamPreset:
    """Traditional Korean dream symbol mapped to thematic anchor numbers."""

    code: str
    label: str
    meaning: str
    anchor_numbers: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class MoodPreset:
    """Daily mood/situation preset for quick playful picks."""

    code: str
    label: str
    emoji: str
    tagline: str
    story: str
    anchor_numbers: tuple[int, ...]


DREAM_PRESETS: tuple[DreamPreset, ...] = (
    DreamPreset("pig", "돼지", "재물과 복이 굴러들어오는 대표 길몽", (8, 18, 28, 38, 43)),
    DreamPreset("dragon", "용", "큰 도약과 명예를 상징하는 상승 기운", (1, 9, 21, 33, 45)),
    DreamPreset("fire", "불", "기운이 활활 타오르는 강한 전환점", (2, 7, 17, 27, 37)),
    DreamPreset("water", "물", "막혔던 흐름이 시원하게 트이는 징조", (1, 6, 16, 26, 36)),
    DreamPreset("money", "돈", "현실적인 보너스와 횡재를 뜻하는 신호", (4, 14, 24, 34, 44)),
    DreamPreset("ancestor", "조상", "든든한 응원과 보호를 의미하는 꿈", (3, 13, 23, 33, 41)),
    DreamPreset("snake", "뱀", "직감과 재물운이 살아나는 신호", (5, 15, 25, 35, 42)),
    DreamPreset("poop", "똥", "예상치 못한 횡재와 반전을 부르는 꿈", (10, 20, 30, 40, 45)),
    DreamPreset("sky", "하늘", "시야가 넓어지고 기회가 열리는 꿈", (7, 12, 22, 32, 42)),
    DreamPreset("sea", "바다", "큰 스케일의 변화와 행운의 물결", (6, 11, 29, 36, 44)),
    DreamPreset("baby", "아기", "새로운 시작과 순수한 행운의 씨앗", (1, 3, 13, 19, 31)),
    DreamPreset("house", "집", "기반과 안정, 자산이 단단해지는 징조", (5, 15, 20, 35, 40)),
)

MOOD_PRESETS: tuple[MoodPreset, ...] = (
    MoodPreset(
        "payday",
        "월급날",
        "💸",
        "기분 좋게 한 장 굴려볼까?",
        "통장이 스쳐 지나가기 전에 딱 한 게임의 설렘을 더해봤어요.",
        (5, 10, 25, 35, 45),
    ),
    MoodPreset(
        "commute",
        "출근길",
        "🚇",
        "오늘도 무사 출근했구나",
        "지하철 창밖처럼 차분하지만 반전을 품은 조합이에요.",
        (2, 9, 19, 29, 39),
    ),
    MoodPreset(
        "overtime",
        "야근",
        "🌙",
        "고생한 나에게 주는 작은 희망",
        "늦은 밤까지 버틴 오늘, 숫자만큼은 묵직하고 대담하게 골랐어요.",
        (4, 14, 24, 34, 44),
    ),
    MoodPreset(
        "excited",
        "기분최고",
        "✨",
        "왠지 오늘 잘 풀릴 것 같아",
        "좋은 텐션이 이어지도록 시원하게 퍼진 번호대로 구성했어요.",
        (3, 12, 23, 33, 43),
    ),
    MoodPreset(
        "chill",
        "여유로움",
        "☕",
        "욕심 빼고 담백하게 한 게임",
        "균형 잡힌 구간 분포로 가볍게 즐기기 좋은 조합이에요.",
        (6, 16, 26, 36, 41),
    ),
    MoodPreset(
        "lucky_hunch",
        "촉이옴",
        "🔮",
        "이번 주 번호는 이거구나",
        "고번호 비중과 간격을 살려 흔하지 않은 흐름을 담았어요.",
        (7, 17, 27, 37, 42),
    ),
    MoodPreset(
        "rainy",
        "비오는날",
        "🌧️",
        "빗소리 들으며 조용히 한 줄",
        "물의 기운을 닮은 끝수 중심으로 차분하게 엮어봤어요.",
        (1, 6, 11, 21, 36),
    ),
    MoodPreset(
        "flex",
        "인생역전",
        "🚀",
        "이왕 꿈꾸는 거 독식 가보자",
        "32~45 고번호를 과감하게 섞어 당첨 시 겹침 부담을 낮췄어요.",
        (18, 32, 34, 38, 43),
    ),
)

_DREAM_BY_CODE = {p.code: p for p in DREAM_PRESETS}
_MOOD_BY_CODE = {p.code: p for p in MOOD_PRESETS}


@dataclass(frozen=True, slots=True)
class SajuProfile:
    """Computed Four-Pillars summary and balancing Five-Elements guidance."""

    birth_date: date
    birth_time: str | None
    calendar_type: CalendarType
    year_pillar: str
    month_pillar: str
    day_pillar: str
    hour_pillar: str | None
    element_counts: dict[str, int]
    dominant_element: str
    balancing_element: str
    lucky_digits: tuple[int, ...]
    summary: str


@dataclass(frozen=True, slots=True)
class LuckyGame:
    """One themed recommendation cross-diagnosed by the anti-crowding model."""

    numbers: tuple[int, ...]
    predicted_crowding_ratio: float
    crowding_label: str
    total_sum: int
    odd_count: int
    high_number_count: int
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LuckyRecommendResult:
    """Response payload for Lucky Studio recommendations."""

    mode: LuckyMode
    target_round: int
    reroll_nonce: int
    headline: str
    story: str
    anchor_numbers: tuple[int, ...]
    saju_profile: SajuProfile | None
    games: tuple[LuckyGame, ...]
    disclaimer: str


def _gregorian_jdn(d: date) -> int:
    a = (14 - d.month) // 12
    y = d.year + 4800 - a
    m = d.month + 12 * a - 3
    return d.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32_045


def _pillar_name(stem_idx: int, branch_idx: int) -> str:
    return f"{HEAVENLY_STEMS[stem_idx]}{EARTHLY_BRANCHES[branch_idx]}"


def compute_saju_profile(
    birth_date: date,
    birth_time: str | None = None,
    *,
    calendar_type: CalendarType = "solar",
) -> SajuProfile:
    """Compute a deterministic Saju pillar profile and balancing Five Element."""
    normalized_time: str | None = None
    hour_val: int | None = None
    if birth_time is not None and birth_time.strip():
        candidate = birth_time.strip()
        match = _TIME_RE.match(candidate)
        if match is None:
            msg = f"birth_time must be HH:MM (00:00..23:59), got '{candidate}'."
            raise ValueError(msg)
        normalized_time = candidate
        hour_val = int(match.group(1))

    year_idx = (birth_date.year - 4) % 60
    year_stem = year_idx % 10
    year_branch = year_idx % 12

    month_branch = birth_date.month % 12
    month_stem = ((year_stem % 5) * 2 + 2 + (birth_date.month - 2) % 12) % 10

    day_idx = (_gregorian_jdn(birth_date) - _JDN_1900_01_01 + _DAY_PILLAR_1900_01_01) % 60
    day_stem = day_idx % 10
    day_branch = day_idx % 12

    elements: dict[str, int] = dict.fromkeys(ELEMENT_ORDER, 0)
    pillars_to_tally = [
        (year_stem, year_branch),
        (month_stem, month_branch),
        (day_stem, day_branch),
    ]

    hour_pillar: str | None = None
    if hour_val is not None:
        hour_branch = ((hour_val + 1) // 2) % 12
        hour_stem = ((day_stem % 5) * 2 + hour_branch) % 10
        hour_pillar = _pillar_name(hour_stem, hour_branch)
        pillars_to_tally.append((hour_stem, hour_branch))

    for s_idx, b_idx in pillars_to_tally:
        elements[STEM_ELEMENTS[s_idx]] += 1
        elements[BRANCH_ELEMENTS[b_idx]] += 1

    dominant = max(ELEMENT_ORDER, key=lambda el: elements[el])
    balancing = min(ELEMENT_ORDER, key=lambda el: elements[el])
    lucky_digits = ELEMENT_DIGITS[balancing]
    digits_txt = ", ".join(str(d) for d in lucky_digits)
    cal_label = "음력" if calendar_type == "lunar" else "양력"
    summary = (
        f"{cal_label} {birth_date.isoformat()} 기준 강한 기운은 '{dominant}', "
        f"보완하면 좋은 기운은 '{balancing}'({ELEMENT_DESCRIPTIONS[balancing]})입니다. "
        f"행운 끝수 [{digits_txt}] 중심 조합을 담았어요."
    )

    return SajuProfile(
        birth_date=birth_date,
        birth_time=normalized_time,
        calendar_type=calendar_type,
        year_pillar=_pillar_name(year_stem, year_branch),
        month_pillar=_pillar_name(month_stem, month_branch),
        day_pillar=_pillar_name(day_stem, day_branch),
        hour_pillar=hour_pillar,
        element_counts=elements,
        dominant_element=dominant,
        balancing_element=balancing,
        lucky_digits=lucky_digits,
        summary=summary,
    )


def _seed_from_key(parts: Sequence[str]) -> int:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], byteorder="big")


def _sample_weighted_games(
    *,
    n_games: int,
    anchor_numbers: Sequence[int],
    seed: int,
    draws: Sequence[DrawRow],
) -> tuple[LuckyGame, ...]:
    rng = np.random.default_rng(seed)
    model = fit_crowding_model(draws)

    weights = np.ones(MAX_NUMBER, dtype=np.float64)
    for num in anchor_numbers:
        if 1 <= num <= MAX_NUMBER:
            weights[num - 1] = 2.2
    probs = weights / weights.sum()

    candidates: list[tuple[int, ...]] = []
    seen: set[tuple[int, ...]] = set()
    pool = np.arange(1, MAX_NUMBER + 1)
    while len(candidates) < n_games:
        picked = tuple(
            int(v) for v in np.sort(rng.choice(pool, size=NUMBERS_PER_DRAW, replace=False, p=probs))
        )
        if picked not in seen:
            seen.add(picked)
            candidates.append(picked)

    feat_mat = np.asarray([combination_features(c) for c in candidates], dtype=np.float64)
    scores = model.predict_batch(feat_mat)

    games: list[LuckyGame] = []
    for combo, raw_score in zip(candidates, scores, strict=True):
        ratio = round(float(raw_score), 3)
        games.append(
            LuckyGame(
                numbers=combo,
                predicted_crowding_ratio=ratio,
                crowding_label=crowding_tier_label(ratio),
                total_sum=sum(combo),
                odd_count=sum(1 for n in combo if n % 2 == 1),
                high_number_count=sum(1 for n in combo if n > 31),
                reasons=explain_crowding(combo, ratio),
            )
        )
    return tuple(games)


def _resolve_dream_context(
    dream_keywords: Sequence[str],
    dream_text: str | None,
) -> tuple[str, str, tuple[int, ...], list[str]]:
    matched: list[DreamPreset] = []
    seen_codes: set[str] = set()

    for code in dream_keywords:
        preset = _DREAM_BY_CODE.get(code.strip().lower())
        if preset is not None and preset.code not in seen_codes:
            matched.append(preset)
            seen_codes.add(preset.code)

    text_clean = (dream_text or "").strip()
    if text_clean:
        for preset in DREAM_PRESETS:
            if preset.label in text_clean and preset.code not in seen_codes:
                matched.append(preset)
                seen_codes.add(preset.code)

    if not matched and not text_clean:
        msg = "dream mode requires at least one dream_keyword or non-empty dream_text."
        raise ValueError(msg)

    if matched:
        labels = " · ".join(p.label for p in matched)
        meanings = " / ".join(f"{p.label}: {p.meaning}" for p in matched[:3])
        anchors = tuple(sorted({n for p in matched for n in p.anchor_numbers}))
        headline = f"{labels} 꿈 해몽 번호"
        story = meanings
        seed_parts = [f"dream:{','.join(sorted(seen_codes))}", f"text:{text_clean}"]
        return headline, story, anchors, seed_parts

    # Free-text dream without a preset keyword match: derive anchors deterministically from text.
    text_digest = hashlib.sha256(text_clean.encode("utf-8")).digest()
    anchors = tuple(sorted({(b % MAX_NUMBER) + 1 for b in text_digest[:6]}))
    headline = "나만의 꿈 해몽 번호"
    story = f"'{text_clean[:40]}'의 인상에서 길어 올린 상징 조합이에요."
    return headline, story, anchors, [f"dream_text:{text_clean}"]


def generate_lucky_recommendations(
    draws: Sequence[DrawRow],
    *,
    mode: LuckyMode,
    n_games: int = 5,
    target_round: int | None = None,
    reroll_nonce: int = 0,
    birth_date: date | None = None,
    birth_time: str | None = None,
    calendar_type: CalendarType = "solar",
    dream_keywords: Sequence[str] = (),
    dream_text: str | None = None,
    mood: str | None = None,
    mood_note: str | None = None,
) -> LuckyRecommendResult:
    """Generate themed Lucky Studio picks cross-checked with anti-crowding scores."""
    if not 1 <= n_games <= 5:
        msg = f"n_games must be between 1 and 5, got {n_games}."
        raise ValueError(msg)
    if reroll_nonce < 0:
        msg = f"reroll_nonce must be >= 0, got {reroll_nonce}."
        raise ValueError(msg)

    resolved_round = (
        target_round if target_round is not None else (draws[-1].round + 1 if draws else 1)
    )
    saju_profile: SajuProfile | None = None

    if mode == "saju":
        if birth_date is None:
            msg = "saju mode requires birth_date."
            raise ValueError(msg)
        saju_profile = compute_saju_profile(birth_date, birth_time, calendar_type=calendar_type)
        anchors = tuple(n for n in range(1, MAX_NUMBER + 1) if n % 10 in saju_profile.lucky_digits)
        headline = f"{saju_profile.balancing_element} 기운을 채운 {resolved_round}회 사주 번호"
        story = saju_profile.summary
        key_parts = [
            "saju",
            calendar_type,
            birth_date.isoformat(),
            saju_profile.birth_time or "none",
            str(resolved_round),
            str(reroll_nonce),
        ]
    elif mode == "dream":
        headline, story, anchors, dream_parts = _resolve_dream_context(dream_keywords, dream_text)
        key_parts = ["dream", *dream_parts, str(resolved_round), str(reroll_nonce)]
    else:
        preset = _MOOD_BY_CODE.get((mood or "").strip().lower())
        if preset is None:
            valid = ", ".join(p.code for p in MOOD_PRESETS)
            msg = f"Unknown mood '{mood}'. Valid options: {valid}."
            raise ValueError(msg)
        note_clean = (mood_note or "").strip()
        headline = f"{preset.emoji} {preset.tagline}"
        story = f"{preset.story} ({note_clean[:40]})" if note_clean else preset.story
        anchors = preset.anchor_numbers
        key_parts = ["mood", preset.code, note_clean, str(resolved_round), str(reroll_nonce)]

    seed = _seed_from_key(key_parts)
    games = _sample_weighted_games(
        n_games=n_games,
        anchor_numbers=anchors,
        seed=seed,
        draws=draws,
    )

    return LuckyRecommendResult(
        mode=mode,
        target_round=resolved_round,
        reroll_nonce=reroll_nonce,
        headline=headline,
        story=story,
        anchor_numbers=anchors,
        saju_profile=saju_profile,
        games=games,
        disclaimer=LUCKY_DISCLAIMER,
    )
