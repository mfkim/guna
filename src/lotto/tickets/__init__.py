"""Donghaeng Lottery QR parsing, scoring, and after-tax payout calculation."""

from lotto.tickets.qr import (
    ALLOWED_QR_HOSTS,
    ESTIMATED_PRIZE_BY_RANK,
    FIXED_PRIZE_BY_RANK,
    HIGH_TAX_THRESHOLD_KRW,
    TAX_FREE_THRESHOLD_KRW,
    ParsedQrTicket,
    ParsedTicketGame,
    QrParseError,
    ScoredTicketGame,
    TicketCheckResult,
    calculate_prize_tax,
    claim_deadline_for_draw,
    parse_dhlottery_qr,
    score_ticket_games,
)

__all__ = [
    "ALLOWED_QR_HOSTS",
    "ESTIMATED_PRIZE_BY_RANK",
    "FIXED_PRIZE_BY_RANK",
    "HIGH_TAX_THRESHOLD_KRW",
    "TAX_FREE_THRESHOLD_KRW",
    "ParsedQrTicket",
    "ParsedTicketGame",
    "QrParseError",
    "ScoredTicketGame",
    "TicketCheckResult",
    "calculate_prize_tax",
    "claim_deadline_for_draw",
    "parse_dhlottery_qr",
    "score_ticket_games",
]
