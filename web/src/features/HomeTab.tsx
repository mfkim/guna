import { api, unwrap } from "@/api/client";
import { AdSlot } from "@/components/AdSlot";
import { BadgeAvatar, CompactBadgeTags } from "@/components/BadgeAvatar";
import { LottoBall } from "@/components/LottoBall";
import { PwaInstallBanner } from "@/components/PwaInstallBanner";
import { Badge } from "@/components/UiPrimitives";
import { useAuth } from "@/lib/auth";
import { formatCompactKrw, formatKrw, formatNumber } from "@/lib/format";
import type { LocalLedgerSummary } from "@/lib/localLedger";
import { estimateAfterTaxPrize, formatCountdownParts } from "@/lib/schedule";
import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import {
  ArrowRight,
  Clock,
  CloudUpload,
  Crown,
  Flame,
  Heart,
  History,
  MessageSquare,
  Navigation,
  PenLine,
  QrCode,
  Sparkles,
  Trophy,
  Users,
  Users2,
  Wallet,
} from "lucide-react";
import { useEffect, useState } from "react";

const CATEGORY_LABEL: Record<string, string> = {
  win_cert: "당첨 인증",
  number_share: "번호 공유",
  free: "자유",
};

export function HomeTab({
  localSummary,
  onNavigate,
  onOpenPost,
  onOpenFeed,
}: {
  localSummary: LocalLedgerSummary;
  onNavigate: (
    tab: "qr" | "recommend" | "explore" | "my",
    sub?:
      | "scan"
      | "manual"
      | "ledger"
      | "lucky"
      | "timemachine"
      | "nearby"
      | "profile"
      | "feed"
      | "battle"
      | "pot",
  ) => void;
  onOpenPost?: (
    postId: number,
    options?: {
      sort?: "popular" | "latest";
      category?: "all" | "win_cert" | "number_share" | "free";
    },
  ) => void;
  onOpenFeed?: (options?: {
    sort?: "popular" | "latest";
    category?: "all" | "win_cert" | "number_share" | "free";
  }) => void;
}) {
  const { user, openAuthModal } = useAuth();
  const [countdown, setCountdown] = useState(() => formatCountdownParts());
  const [showcaseMode, setShowcaseMode] = useState<"popular" | "win_cert">("popular");

  useEffect(() => {
    const id = window.setInterval(() => setCountdown(formatCountdownParts()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const latestDrawQuery = useQuery({
    queryKey: ["draws", "latest"],
    queryFn: async () => unwrap(await api.GET("/api/v1/draws/latest")),
    retry: 1,
  });

  const serverSummaryQuery = useQuery({
    queryKey: ["ledger", "summary", user?.id],
    enabled: user !== null,
    queryFn: async () => unwrap(await api.GET("/api/v1/ledger/summary")),
  });

  const showcaseQuery = useQuery({
    queryKey: ["community", "home-showcase", showcaseMode],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/community/posts", {
          params: {
            query: {
              category: showcaseMode === "win_cert" ? "win_cert" : undefined,
              sort: showcaseMode === "popular" ? "popular" : "latest",
              limit: 4,
            },
          },
        }),
      ),
    retry: 1,
  });

  const battleCurrentQuery = useQuery({
    queryKey: ["battle", "home-current"],
    queryFn: async () => unwrap(await api.GET("/api/v1/battle/current")),
    retry: 1,
  });

  const battleTopQuery = useQuery({
    queryKey: ["battle", "home-leaderboard"],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/battle/leaderboard", { params: { query: { limit: 3 } } })),
    retry: 1,
  });

  const activeSummary = user && serverSummaryQuery.data ? serverSummaryQuery.data : localSummary;
  const draw = latestDrawQuery.data;
  const estNetFirst =
    draw?.first_prize_amount != null ? estimateAfterTaxPrize(draw.first_prize_amount) : null;
  const showcasePosts = showcaseQuery.data?.items ?? [];
  const battleCurrent = battleCurrentQuery.data;
  const battleTop3 = battleTopQuery.data?.items ?? [];

  return (
    <div className="space-y-4">
      {/* Hero countdown card */}
      <section className="guna-hero-card overflow-hidden rounded-3xl p-5 sm:p-6">
        <div className="flex items-start justify-between gap-3">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/18 px-3 py-1 text-[11px] font-bold tracking-tight text-white">
              <Clock className="h-3.5 w-3.5" aria-hidden="true" />
              {countdown.isLiveWindow ? "추첨 진행 중" : `${countdown.targetKstLabel} 추첨`}
            </span>
            <h1 className="mt-3 text-2xl font-extrabold leading-snug tracking-tight text-white sm:text-3xl">
              이번 주 번호는
              <br className="sm:hidden" /> 이거구나.
            </h1>
            <p className="mt-1.5 text-xs text-white/85 sm:text-sm">
              찍으면 기록되고, 당첨되면 배지로 뽐내는 로또 커뮤니티 & 가계부
            </p>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-4 gap-2 rounded-2xl bg-black/18 p-3 text-center backdrop-blur-xs sm:max-w-sm">
          {[
            { label: "일", value: countdown.days },
            { label: "시간", value: countdown.hours },
            { label: "분", value: countdown.minutes },
            { label: "초", value: countdown.seconds },
          ].map((item) => (
            <div key={item.label}>
              <p className="font-mono text-xl font-extrabold tracking-tight text-white tabular-nums sm:text-2xl">
                {String(item.value).padStart(2, "0")}
              </p>
              <p className="text-[10px] font-medium text-white/75">{item.label}</p>
            </div>
          ))}
        </div>

        <div className="mt-5 flex flex-wrap gap-2.5">
          <button
            type="button"
            onClick={() => onNavigate("qr", "scan")}
            className="inline-flex h-12 flex-1 items-center justify-center gap-2 rounded-2xl bg-white px-5 text-sm font-extrabold text-[#1B64DA] shadow-md transition-transform hover:brightness-98 active:scale-[0.985] sm:flex-none"
          >
            <QrCode className="h-4 w-4" aria-hidden="true" />
            QR 바로 찍고 당첨 확인
          </button>
          <button
            type="button"
            onClick={() =>
              onOpenFeed ? onOpenFeed({ sort: "popular" }) : onNavigate("my", "feed")
            }
            className="inline-flex h-12 items-center justify-center gap-1.5 rounded-2xl border border-white/30 bg-white/14 px-4 text-sm font-bold text-white backdrop-blur-xs hover:bg-white/22"
          >
            <Users className="h-4 w-4" aria-hidden="true" />
            커뮤니티
          </button>
          <button
            type="button"
            onClick={() => onNavigate("recommend", "lucky")}
            className="inline-flex h-12 items-center justify-center gap-1.5 rounded-2xl border border-white/30 bg-white/14 px-4 text-sm font-bold text-white backdrop-blur-xs hover:bg-white/22"
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            럭키 번호
          </button>
        </div>
      </section>

      {/* Latest draw card */}
      <section className="guna-card p-4 sm:p-5">
        <div className="flex items-center justify-between gap-2">
          <div>
            <p className="text-xs font-semibold text-[var(--brand)]">최신 당첨 결과</p>
            <h2 className="mt-0.5 text-lg font-extrabold tracking-tight text-[var(--text-primary)] tabular-nums">
              {draw ? `제 ${draw.round}회` : "불러오는 중..."}
            </h2>
          </div>
          {draw && <Badge tone="slate">{draw.drawn_on}</Badge>}
        </div>

        {draw ? (
          <>
            <div className="mt-4 flex flex-wrap items-center gap-2">
              {draw.numbers.map((n) => (
                <LottoBall key={n} number={n} size="md" />
              ))}
              <span className="px-0.5 text-sm font-bold text-[var(--text-muted)]">+</span>
              <LottoBall number={draw.bonus} size="md" isBonus />
            </div>

            <div className="guna-subtle mt-4 grid grid-cols-2 gap-3 p-3.5 sm:grid-cols-3">
              <div>
                <p className="text-[11px] font-medium text-[var(--text-muted)]">1등 1인당 당첨금</p>
                <p className="mt-0.5 font-mono text-sm font-bold text-[var(--text-primary)] tabular-nums">
                  {formatCompactKrw(draw.first_prize_amount)}
                </p>
              </div>
              <div>
                <p className="text-[11px] font-medium text-[var(--text-muted)]">세후 예상 실수령</p>
                <p className="mt-0.5 font-mono text-sm font-bold text-[var(--brand)] tabular-nums">
                  {formatCompactKrw(estNetFirst)}
                </p>
              </div>
              <div className="col-span-2 sm:col-span-1">
                <p className="text-[11px] font-medium text-[var(--text-muted)]">1등 당첨자</p>
                <p className="mt-0.5 font-mono text-sm font-bold text-[var(--text-primary)] tabular-nums">
                  {draw.first_winners !== null && draw.first_winners !== undefined
                    ? `${formatNumber(draw.first_winners)}명`
                    : "—"}
                  {draw.first_auto_winners !== null && draw.first_auto_winners !== undefined && (
                    <span className="ml-1.5 text-[11px] font-medium text-[var(--text-muted)]">
                      (자동 {draw.first_auto_winners} · 수동 {draw.first_manual_winners ?? 0})
                    </span>
                  )}
                </p>
              </div>
            </div>
          </>
        ) : latestDrawQuery.isError ? (
          <p className="mt-3 text-xs text-[var(--text-secondary)]">
            아직 서버에 연결되지 않았거나 회차 데이터를 불러오지 못했습니다.
          </p>
        ) : (
          <div className="mt-4 flex gap-2">
            {[1, 2, 3, 4, 5, 6].map((i) => (
              <span key={i} className="h-9 w-9 animate-pulse rounded-full bg-[var(--bg-subtle)]" />
            ))}
          </div>
        )}
      </section>

      {/* LIVE COMMUNITY SHOWCASE */}
      <section className="guna-card space-y-3.5 p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="flex items-center gap-1 text-xs font-bold text-rose-500">
              <Flame className="h-3.5 w-3.5" aria-hidden="true" />
              지금 뜨는 구나 커뮤니티
            </p>
            <h2 className="mt-0.5 text-base font-extrabold tracking-tight text-[var(--text-primary)]">
              실시간 인기글 · 당첨 인증
            </h2>
          </div>

          <button
            type="button"
            onClick={() =>
              onOpenFeed
                ? onOpenFeed({
                    sort: showcaseMode === "popular" ? "popular" : "latest",
                    category: showcaseMode === "win_cert" ? "win_cert" : "all",
                  })
                : onNavigate("my", "feed")
            }
            className="inline-flex items-center gap-1 text-xs font-bold text-[var(--brand)]"
          >
            전체 보기
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>

        {/* Toggle pills: Popular vs Win Cert */}
        <div className="inline-flex rounded-xl bg-[var(--bg-subtle)] p-1">
          <button
            type="button"
            onClick={() => setShowcaseMode("popular")}
            className={clsx(
              "inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-bold transition-colors",
              showcaseMode === "popular"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]",
            )}
          >
            <Flame className="h-3.5 w-3.5 text-rose-500" aria-hidden="true" />
            인기글
          </button>
          <button
            type="button"
            onClick={() => setShowcaseMode("win_cert")}
            className={clsx(
              "inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-bold transition-colors",
              showcaseMode === "win_cert"
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]",
            )}
          >
            <Trophy className="h-3.5 w-3.5 text-emerald-500" aria-hidden="true" />
            당첨 인증
          </button>
        </div>

        {showcaseQuery.isLoading ? (
          <div className="space-y-2">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-14 animate-pulse rounded-2xl bg-[var(--bg-subtle)]" />
            ))}
          </div>
        ) : showcasePosts.length === 0 ? (
          <div className="guna-subtle space-y-3 p-5 text-center">
            <p className="text-sm font-extrabold text-[var(--text-primary)]">
              {showcaseMode === "win_cert"
                ? "첫 번째 QR 당첨 인증의 주인공이 되어보세요!"
                : "아직 올라온 인기글이 없어요"}
            </p>
            <p className="text-xs text-[var(--text-secondary)]">
              번호를 나누고, 당첨 인증 배지와 아바타 테두리를 뽐내보세요.
            </p>
            <div className="flex flex-wrap justify-center gap-2">
              <button
                type="button"
                onClick={() =>
                  onOpenFeed ? onOpenFeed({ sort: "latest" }) : onNavigate("my", "feed")
                }
                className="guna-btn-primary h-9 px-3.5 text-xs"
              >
                <PenLine className="h-3.5 w-3.5" aria-hidden="true" />
                커뮤니티 글쓰기
              </button>
              <button
                type="button"
                onClick={() => onNavigate("qr", "scan")}
                className="guna-btn-secondary h-9 px-3.5 text-xs"
              >
                <QrCode className="h-3.5 w-3.5" aria-hidden="true" />
                QR 스캔하기
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-2">
            {showcasePosts.map((post, idx) => (
              <button
                key={post.id}
                type="button"
                onClick={() =>
                  onOpenPost
                    ? onOpenPost(post.id, {
                        sort: showcaseMode === "popular" ? "popular" : "latest",
                        category: showcaseMode === "win_cert" ? "win_cert" : "all",
                      })
                    : onNavigate("my", "feed")
                }
                className="guna-subtle flex w-full items-start justify-between gap-3 p-3 text-left transition-colors hover:bg-[var(--bg-hover)]"
              >
                <div className="min-w-0 flex-1 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {showcaseMode === "popular" && (
                      <span
                        className={clsx(
                          "inline-flex h-5 min-w-5 items-center justify-center rounded-md px-1.5 font-mono text-[10px] font-black",
                          idx === 0
                            ? "bg-rose-500 text-white"
                            : "bg-[var(--brand-soft)] text-[var(--brand)]",
                        )}
                      >
                        {idx === 0 ? "HOT" : idx + 1}
                      </span>
                    )}
                    <Badge tone={post.category === "win_cert" ? "emerald" : "slate"}>
                      {CATEGORY_LABEL[post.category] ?? post.category}
                    </Badge>
                    {post.verified_rank !== null && post.verified_rank !== undefined && (
                      <Badge tone="emerald">
                        {post.round}회 {post.verified_rank}등
                        {post.verified_net_prize_krw
                          ? ` · ${formatCompactKrw(post.verified_net_prize_krw)}`
                          : ""}
                      </Badge>
                    )}
                  </div>

                  <p className="truncate text-sm font-extrabold text-[var(--text-primary)]">
                    {post.title}
                  </p>

                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--text-secondary)]">
                    <span className="inline-flex min-w-0 items-center gap-1.5">
                      <BadgeAvatar
                        nickname={post.author.nickname}
                        avatarUrl={post.author.avatar_url}
                        frameCode={post.author.frame_code}
                        size="sm"
                      />
                      <span className="truncate font-semibold text-[var(--text-primary)]">
                        {post.author.nickname}
                      </span>
                      <CompactBadgeTags
                        compactRankTag={post.author.compact_rank_tag}
                        compactTotalTag={post.author.compact_total_tag}
                        bestRank={post.author.best_rank}
                      />
                    </span>
                  </div>
                </div>

                <div className="flex shrink-0 flex-col items-end gap-1 pt-0.5 text-[11px] font-bold text-[var(--text-muted)] tabular-nums">
                  <span className="inline-flex items-center gap-1 text-rose-500">
                    <Heart className="h-3.5 w-3.5" aria-hidden="true" />
                    {post.like_count}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
                    {post.comment_count}
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </section>

      {/* LIVE BATTLE & GROUP POT CARDS */}
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <button
          type="button"
          onClick={() => onNavigate("my", "battle")}
          className="guna-card flex flex-col justify-between gap-3 p-4 text-left transition-transform hover:-translate-y-0.5 active:scale-[0.99]"
        >
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-2xl bg-amber-500/15 text-amber-600 dark:text-amber-300">
                <Flame className="h-5 w-5" aria-hidden="true" />
              </span>
              {battleCurrent && (
                <Badge tone="amber">
                  제 {battleCurrent.target_round}회 · {battleCurrent.participant_count}명 도전 중
                </Badge>
              )}
            </div>
            <div>
              <p className="text-sm font-extrabold text-[var(--text-primary)]">
                실시간 주간 예측 배틀
              </p>
              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                이번 주 1조합으로 도전하고 명예의 전당에 이름을 올려보세요!
              </p>
            </div>
            {battleTop3.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {battleTop3.map((row) => (
                  <span
                    key={row.author.user_id}
                    className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-subtle)] px-2.5 py-1 text-[10px] font-bold text-[var(--text-primary)] tabular-nums"
                  >
                    {row.position === 1 && (
                      <Crown className="h-3 w-3 text-amber-500" aria-hidden="true" />
                    )}
                    {row.position}위 {row.author.nickname} ({row.total_points}P)
                  </span>
                ))}
              </div>
            )}
          </div>
          <span className="inline-flex items-center gap-1 text-xs font-extrabold text-[var(--brand)]">
            배틀 참여하기
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("my", "pot")}
          className="guna-card flex flex-col justify-between gap-3 p-4 text-left transition-transform hover:-translate-y-0.5 active:scale-[0.99]"
        >
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-2xl bg-indigo-500/15 text-indigo-600 dark:text-indigo-300">
                <Users2 className="h-5 w-5" aria-hidden="true" />
              </span>
              <Badge tone="sky">무로그인 참여</Badge>
            </div>
            <div>
              <p className="text-sm font-extrabold text-[var(--text-primary)]">
                단톡방 로또 팟 만들기
              </p>
              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                친구·직장 동료와 링크 하나로 번호 모아 세후 균등 분배까지 자동 계산!
              </p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1 text-xs font-extrabold text-[var(--brand)]">
            로또 팟 열기
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
        </button>
      </section>

      {/* Ledger Snapshot */}
      <section className="guna-card p-4 sm:p-5">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-[var(--brand-soft)] text-[var(--brand)]">
              <Wallet className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <h2 className="text-[15px] font-bold text-[var(--text-primary)]">내 로또 가계부</h2>
              <p className="text-[11px] text-[var(--text-muted)]">
                {user ? "클라우드 자동 백업 중" : "로그인 없이 이 기기에 저장 중"}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("qr", "ledger")}
            className="inline-flex items-center gap-1 text-xs font-bold text-[var(--brand)]"
          >
            전체 보기
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 grid grid-cols-3 gap-2.5">
          <div className="guna-subtle p-3">
            <p className="text-[11px] font-medium text-[var(--text-muted)]">누적 투자</p>
            <p className="mt-1 font-mono text-sm font-bold text-[var(--text-primary)] tabular-nums">
              {formatCompactKrw(activeSummary.total_spent_krw)}
            </p>
          </div>
          <div className="guna-subtle p-3">
            <p className="text-[11px] font-medium text-[var(--text-muted)]">세후 당첨</p>
            <p className="mt-1 font-mono text-sm font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
              {formatCompactKrw(activeSummary.total_net_prize_krw)}
            </p>
          </div>
          <div className="guna-subtle p-3">
            <p className="text-[11px] font-medium text-[var(--text-muted)]">수익률</p>
            <p className="mt-1 font-mono text-sm font-bold text-[var(--text-primary)] tabular-nums">
              {activeSummary.roi_pct > 0
                ? `+${activeSummary.roi_pct.toFixed(1)}%`
                : `${activeSummary.roi_pct.toFixed(1)}%`}
            </p>
          </div>
        </div>

        {activeSummary.unclaimed_won_count > 0 && activeSummary.nearest_claim_d_day != null && (
          <div className="mt-3 flex items-center justify-between gap-2 rounded-2xl border border-amber-500/30 bg-[var(--warning-soft)] px-3.5 py-2.5 text-xs">
            <span className="font-semibold text-amber-800 dark:text-amber-200">
              미수령 당첨 {activeSummary.unclaimed_won_count}건 (
              {formatKrw(activeSummary.unclaimed_net_prize_krw)})
            </span>
            <Badge tone={activeSummary.nearest_claim_d_day <= 30 ? "rose" : "amber"}>
              D-{Math.max(0, activeSummary.nearest_claim_d_day)}
            </Badge>
          </div>
        )}

        {!user && localSummary.total_tickets > 0 && (
          <button
            type="button"
            onClick={() =>
              openAuthModal(
                `이 기기에 저장된 ${localSummary.total_tickets}건을 백업하고 당첨 인증 배지를 받아보세요.`,
              )
            }
            className="mt-3 flex w-full items-center justify-between gap-2 rounded-2xl border border-[var(--brand-border)] bg-[var(--brand-soft)] px-4 py-3 text-left text-xs font-semibold text-[#1B64DA] dark:text-sky-300"
          >
            <span className="inline-flex items-center gap-2">
              <CloudUpload className="h-4 w-4" aria-hidden="true" />
              로컬 기록 {localSummary.total_tickets}건 클라우드 백업 & 배지 받기
            </span>
            <ArrowRight className="h-4 w-4 shrink-0" aria-hidden="true" />
          </button>
        )}
      </section>

      {/* 2027 New Year Banner */}
      <section className="guna-card overflow-hidden border-[var(--brand-border)] bg-gradient-to-r from-[#1d4ed8]/10 via-violet-500/10 to-sky-500/10 p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <span className="inline-flex items-center gap-1 rounded-full bg-[var(--brand)] px-2.5 py-0.5 text-[10px] font-extrabold text-white">
              2027 신년 스페셜
            </span>
            <h2 className="mt-1.5 text-[15px] font-extrabold tracking-tight text-[var(--text-primary)]">
              새해 첫 추첨, 사주 · 오행 행운 번호로 시작해 볼까요?
            </h2>
            <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
              양력/음력 오행 분석 + 독식 지수 진단 + 실전 OMR 1:1 마킹 뷰까지 한 번에.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("recommend", "lucky")}
            className="guna-btn-primary h-9 shrink-0 px-4 text-xs"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            신년 번호 뽑기
          </button>
        </div>
      </section>

      <PwaInstallBanner />

      {/* Quick Discovery Grid */}
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <button
          type="button"
          onClick={() => onNavigate("qr", "manual")}
          className="guna-card flex items-center gap-3 p-4 text-left transition-transform hover:-translate-y-0.5 active:scale-[0.99]"
        >
          <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-sky-500/12 text-[#3182F6]">
            <QrCode className="h-5 w-5" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-bold text-[var(--text-primary)]">수동 번호 채점</p>
            <p className="mt-0.5 truncate text-xs text-[var(--text-secondary)]">
              종이 없어도 번호만 콕콕
            </p>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("recommend", "lucky")}
          className="guna-card flex items-center gap-3 p-4 text-left transition-transform hover:-translate-y-0.5 active:scale-[0.99]"
        >
          <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-violet-500/12 text-violet-600 dark:text-violet-300">
            <Sparkles className="h-5 w-5" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-bold text-[var(--text-primary)]">럭키 스튜디오</p>
            <p className="mt-0.5 truncate text-xs text-[var(--text-secondary)]">
              사주 · 꿈 해몽 · 오늘의 기분
            </p>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("explore", "timemachine")}
          className="guna-card flex items-center gap-3 p-4 text-left transition-transform hover:-translate-y-0.5 active:scale-[0.99]"
        >
          <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-500/12 text-emerald-600 dark:text-emerald-300">
            <History className="h-5 w-5" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-bold text-[var(--text-primary)]">내 번호 타임머신</p>
            <p className="mt-0.5 truncate text-xs text-[var(--text-secondary)]">
              1회부터 샀다면 얼마였을까?
            </p>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("explore", "nearby")}
          className="guna-card flex items-center gap-3 p-4 text-left transition-transform hover:-translate-y-0.5 active:scale-[0.99]"
        >
          <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-rose-500/12 text-rose-600 dark:text-rose-300">
            <Navigation className="h-5 w-5" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-bold text-[var(--text-primary)]">내 주변 명당 레이더</p>
            <p className="mt-0.5 truncate text-xs text-[var(--text-secondary)]">
              반경 내 1등 판매점 찾기
            </p>
          </div>
        </button>
      </section>

      <AdSlot placement="home_bottom" />
    </div>
  );
}
