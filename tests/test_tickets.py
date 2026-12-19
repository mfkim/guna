"""Unit tests for Donghaeng Lottery QR parsing, tax brackets, and ticket scoring."""

from datetime import date

import pytest

from lotto.db.models import DrawRow
from lotto.tickets import (
    ParsedTicketGame,
    QrParseError,
    calculate_prize_tax,
    claim_deadline_for_draw,
    parse_dhlottery_qr,
    score_ticket_games,
)


def _draw_row(
    round_no: int,
    numbers: tuple[int, int, int, int, int, int],
    bonus: int,
    *,
    drawn_on: date = date(2026, 12, 12),
    first_prize_amount: int | None = 2_000_000_000,
    second_prize_amount: int | None = 60_000_000,
    third_prize_amount: int | None = 1_500_000,
) -> DrawRow:
    return DrawRow(
        round=round_no,
        drawn_on=drawn_on,
        n1=numbers[0],
        n2=numbers[1],
        n3=numbers[2],
        n4=numbers[3],
        n5=numbers[4],
        n6=numbers[5],
        bonus=bonus,
        first_prize_amount=first_prize_amount,
        second_prize_amount=second_prize_amount,
        third_prize_amount=third_prize_amount,
    )


def test_parse_valid_urls_and_raw_payload() -> None:
    url = "https://m.dhlottery.co.kr/?v=1254q010203040506m070809101112s1314151617180000123456"
    parsed = parse_dhlottery_qr(url)
    assert parsed.round == 1254
    assert len(parsed.games) == 3
    assert parsed.games[0].purchase_type == "auto"
    assert parsed.games[0].game_label == "A"
    assert parsed.games[0].numbers == (1, 2, 3, 4, 5, 6)
    assert parsed.games[1].purchase_type == "manual"
    assert parsed.games[2].purchase_type == "semi_auto"
    assert parsed.has_tr_code is True
    assert parsed.tr_code == "0000123456"
    assert len(parsed.ticket_fingerprint) == 64

    # Same payload via legacy nlotto URL yields identical fingerprint
    legacy = (
        "http://qr.nlotto.co.kr/qr.do?method=winQr"
        "&v=1254q010203040506m070809101112s1314151617180000123456"
    )
    assert parse_dhlottery_qr(legacy).ticket_fingerprint == parsed.ticket_fingerprint

    # Raw payload without TR code and uppercase mode char, unsorted numbers
    raw = parse_dhlottery_qr("1254Q060504030201")
    assert raw.round == 1254
    assert raw.games[0].numbers == (1, 2, 3, 4, 5, 6)
    assert raw.has_tr_code is False
    assert raw.tr_code is None
    assert raw.ticket_fingerprint != parsed.ticket_fingerprint


@pytest.mark.parametrize(
    "bad_input",
    [
        "",
        "   ",
        "https://evil.example.com/?v=1254q010203040506",
        "ftp://m.dhlottery.co.kr/?v=1254q010203040506",
        "https://m.dhlottery.co.kr/?foo=bar",
        "not-a-qr",
        "0000q010203040506",
        "1254q010203",
        "1254q000203040506",
        "1254q010203040546",
        "1254q010103040506",
        "1254q010203040506xyz",
        "1254" + "q010203040506" * 6,
    ],
)
def test_parse_invalid_qr_raises(bad_input: str) -> None:
    with pytest.raises(QrParseError):
        parse_dhlottery_qr(bad_input)


def test_tax_brackets_and_claim_deadline() -> None:
    assert calculate_prize_tax(0) == (0, 0)
    assert calculate_prize_tax(50_000) == (0, 50_000)
    assert calculate_prize_tax(2_000_000) == (0, 2_000_000)

    # 22% band (gross=10,001,000, cost=1,000 -> taxable=10,000,000 -> tax=2,200,000)
    tax_mid, net_mid = calculate_prize_tax(10_001_000, ticket_cost_krw=1_000)
    assert tax_mid == 2_200_000
    assert net_mid == 7_801_000

    # 22% + 33% band (gross=400,001,000 -> taxable=400,000,000)
    # 300M * 22% = 66M, 100M * 33% = 33M -> total tax = 99M
    tax_high, net_high = calculate_prize_tax(400_001_000, ticket_cost_krw=1_000)
    assert tax_high == 99_000_000
    assert net_high == 301_001_000

    assert claim_deadline_for_draw(date(2026, 12, 12)) == date(2027, 12, 13)
    # Leap year Feb 29 -> next year Feb 28 + 1 day = Mar 1
    assert claim_deadline_for_draw(date(2024, 2, 29)) == date(2025, 3, 1)


def test_score_ticket_games_pending_won_estimated_and_lost() -> None:
    games = [
        ParsedTicketGame("A", "auto", (1, 2, 3, 4, 5, 6)),
        ParsedTicketGame("B", "manual", (1, 2, 3, 4, 5, 7)),
        ParsedTicketGame("C", "semi_auto", (1, 2, 3, 4, 5, 40)),
        ParsedTicketGame("D", "manual", (1, 2, 3, 4, 41, 42)),
        ParsedTicketGame("E", "auto", (1, 2, 3, 41, 42, 43)),
    ]

    pending = score_ticket_games(9999, games, None, ticket_fingerprint="abc", has_tr_code=True)
    assert pending.status == "pending"
    assert pending.drawn_on is None
    assert pending.claim_deadline is None
    assert pending.total_cost_krw == 5_000
    assert pending.games[0].result_label == "추첨 대기"

    row = _draw_row(
        1254,
        (1, 2, 3, 4, 5, 6),
        7,
        first_prize_amount=None,
        second_prize_amount=60_000_000,
        third_prize_amount=1_500_000,
    )
    won = score_ticket_games(1254, games, row)
    assert won.status == "won"
    assert won.best_rank == 1
    assert won.win_count == 5
    assert won.games[0].prize_is_estimated is True
    assert won.games[0].gross_prize_krw == 2_000_000_000
    assert won.games[1].rank == 2
    assert won.games[1].bonus_matched is True
    assert won.games[2].rank == 3
    assert won.games[3].rank == 4
    assert won.games[3].gross_prize_krw == 50_000
    assert won.games[4].rank == 5
    assert won.games[4].gross_prize_krw == 5_000
    assert won.total_tax_krw > 0
    assert won.total_net_prize_krw == won.total_gross_prize_krw - won.total_tax_krw

    lost_games = [ParsedTicketGame("A", "manual", (40, 41, 42, 43, 44, 45))]
    lost = score_ticket_games(1254, lost_games, row)
    assert lost.status == "lost"
    assert lost.best_rank is None
    assert lost.win_count == 0
    assert lost.games[0].result_label == "낙첨"
