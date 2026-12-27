import { api, unwrap } from "@/api/client";
import { LottoBall } from "@/components/LottoBall";
import { OmrSlipView } from "@/components/OmrSlipView";
import { Badge, ErrorBanner, LoadingBlock } from "@/components/UiPrimitives";
import { useMutation, useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import { BookCheck, Check, Copy, LayoutGrid, RefreshCw, Sparkles, TrendingUp } from "lucide-react";
import { Suspense, lazy, useState } from "react";

const RecommendTab = lazy(() =>
  import("./RecommendTab").then((m) => ({ default: m.RecommendTab })),
);
const PredictionsTab = lazy(() =>
  import("./PredictionsTab").then((m) => ({ default: m.PredictionsTab })),
);

type SubTab = "lucky" | "anticrowding" | "predictions";
type LuckyMode = "saju" | "dream" | "mood";

const FIVE_ELEMENTS: ReadonlyArray<{
  key: "목" | "화" | "토" | "금" | "수";
  label: string;
  barClass: string;
}> = [
  { key: "목", label: "목(木)", barClass: "bg-emerald-500" },
  { key: "화", label: "화(火)", barClass: "bg-rose-500" },
  { key: "토", label: "토(土)", barClass: "bg-amber-500" },
  { key: "금", label: "금(金)", barClass: "bg-slate-400" },
  { key: "수", label: "수(水)", barClass: "bg-sky-500" },
];

function getCrowdingGaugePct(ratio: number): number {
  const clamped = Math.max(0.5, Math.min(1.5, ratio));
  return Math.round(((clamped - 0.5) / 1.0) * 100);
}

export function RecommendHubTab({
  initialSub = "lucky",
  latestRound,
}: {
  initialSub?: SubTab;
  latestRound: number | null;
}) {
  const [sub, setSub] = useState<SubTab>(initialSub);

  return (
    <div className="space-y-4">
      <div className="guna-card grid grid-cols-3 gap-1 p-1.5">
        {(
          [
            { id: "lucky", label: "럭키 스튜디오", icon: Sparkles },
            { id: "anticrowding", label: "독식 지수 랩", icon: TrendingUp },
            { id: "predictions", label: "예측 원장", icon: BookCheck },
          ] as const
        ).map((item) => {
          const Icon = item.icon;
          const active = sub === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setSub(item.id)}
              className={clsx(
                "flex h-10 items-center justify-center gap-1.5 rounded-xl text-xs font-bold transition-colors sm:text-sm",
                active
                  ? "bg-[var(--brand)] text-white shadow-xs"
                  : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]",
              )}
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </div>

      {sub === "lucky" && <LuckyStudioPanel />}
      {sub === "anticrowding" && (
        <div className="guna-legacy-panel">
          <Suspense fallback={<LoadingBlock label="독식 지수 랩을 불러오는 중..." />}>
            <RecommendTab
              latestRound={latestRound}
              onNavigateToLedger={() => setSub("predictions")}
            />
          </Suspense>
        </div>
      )}
      {sub === "predictions" && (
        <div className="guna-legacy-panel">
          <Suspense fallback={<LoadingBlock label="예측 원장을 불러오는 중..." />}>
            <PredictionsTab latestRound={latestRound} />
          </Suspense>
        </div>
      )}
    </div>
  );
}

function LuckyStudioPanel() {
  const [mode, setMode] = useState<LuckyMode>("saju");
  const [calendarType, setCalendarType] = useState<"solar" | "lunar">("solar");
  const [birthDate, setBirthDate] = useState("1995-07-14");
  const [birthTime, setBirthTime] = useState("14:30");
  const [dreamCodes, setDreamCodes] = useState<string[]>([]);
  const [dreamText, setDreamText] = useState("");
  const [mood, setMood] = useState<string>("excited");
  const [moodNote, setMoodNote] = useState("");
  const [rerollNonce, setRerollNonce] = useState(0);
  const [omrOpen, setOmrOpen] = useState(false);
  const [copiedAll, setCopiedAll] = useState(false);

  const presetsQuery = useQuery({
    queryKey: ["lucky", "presets"],
    queryFn: async () => unwrap(await api.GET("/api/v1/recommendations/lucky/presets")),
  });

  const generateMutation = useMutation({
    mutationFn: async (nonce: number) =>
      unwrap(
        await api.POST("/api/v1/recommendations/lucky", {
          body: {
            mode,
            n_games: 5,
            reroll_nonce: nonce,
            calendar_type: calendarType,
            birth_date: mode === "saju" ? birthDate : undefined,
            birth_time: mode === "saju" && birthTime ? birthTime : undefined,
            dream_keywords: mode === "dream" ? dreamCodes : [],
            dream_text: mode === "dream" && dreamText.trim() ? dreamText.trim() : undefined,
            mood: mode === "mood" ? mood : undefined,
            mood_note: mode === "mood" && moodNote.trim() ? moodNote.trim() : undefined,
          },
        }),
      ),
  });

  async function handleCopyGames() {
    if (!generateMutation.data) return;
    const text = generateMutation.data.games
      .map((g, idx) => `${String.fromCharCode(65 + idx)}: ${g.numbers.join(", ")}`)
      .join("\n");
    try {
      await navigator.clipboard?.writeText(text);
      setCopiedAll(true);
      window.setTimeout(() => setCopiedAll(false), 1800);
    } catch {
      setCopiedAll(false);
    }
  }

  function toggleDream(code: string) {
    setDreamCodes((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code].slice(0, 5),
    );
  }

  return (
    <div className="space-y-4">
      <section className="guna-card space-y-4 p-4 sm:p-5">
        <div>
          <h2 className="text-base font-extrabold text-[var(--text-primary)]">
            구나 럭키 스튜디오
          </h2>
          <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
            사주 · 꿈 해몽 · 오늘의 기분으로 번호를 뽑고, 안티크라우딩 독식 지수까지 한 번에 진단해
            드려요.
          </p>
        </div>

        <div className="grid grid-cols-3 gap-1.5 rounded-2xl bg-[var(--bg-subtle)] p-1">
          {(
            [
              { id: "saju", label: "사주 · 오행" },
              { id: "dream", label: "꿈 해몽" },
              { id: "mood", label: "오늘 기분" },
            ] as const
          ).map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={clsx(
                "rounded-xl py-2 text-xs font-bold transition-colors",
                mode === m.id
                  ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                  : "text-[var(--text-secondary)]",
              )}
            >
              {m.label}
            </button>
          ))}
        </div>

        {mode === "saju" && (
          <div className="space-y-3">
            <div className="inline-flex rounded-xl bg-[var(--bg-subtle)] p-1">
              {(
                [
                  { id: "solar", label: "양력" },
                  { id: "lunar", label: "음력" },
                ] as const
              ).map((cal) => (
                <button
                  key={cal.id}
                  type="button"
                  onClick={() => setCalendarType(cal.id)}
                  className={clsx(
                    "rounded-lg px-3.5 py-1.5 text-xs font-bold transition-colors",
                    calendarType === cal.id
                      ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                      : "text-[var(--text-secondary)]",
                  )}
                >
                  {cal.label}
                </button>
              ))}
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="lucky-birth-date"
                  className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]"
                >
                  생년월일 ({calendarType === "solar" ? "양력" : "음력"})
                </label>
                <input
                  id="lucky-birth-date"
                  type="date"
                  value={birthDate}
                  onChange={(e) => setBirthDate(e.target.value)}
                  className="guna-input"
                />
              </div>
              <div>
                <label
                  htmlFor="lucky-birth-time"
                  className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]"
                >
                  태어난 시간 (선택)
                </label>
                <input
                  id="lucky-birth-time"
                  type="time"
                  value={birthTime}
                  onChange={(e) => setBirthTime(e.target.value)}
                  className="guna-input"
                />
              </div>
            </div>
          </div>
        )}

        {mode === "dream" && (
          <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
              {presetsQuery.data?.dreams.map((d) => {
                const selected = dreamCodes.includes(d.code);
                return (
                  <button
                    key={d.code}
                    type="button"
                    onClick={() => toggleDream(d.code)}
                    className={clsx(
                      "rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors",
                      selected
                        ? "border-[var(--brand)] bg-[var(--brand-soft)] text-[var(--brand)]"
                        : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
                    )}
                  >
                    {d.label}
                  </button>
                );
              })}
            </div>
            <input
              type="text"
              maxLength={200}
              value={dreamText}
              onChange={(e) => setDreamText(e.target.value)}
              placeholder="기억나는 꿈을 자유롭게 적어보세요 (예: 황금 돼지가 집에 들어왔어요)"
              className="guna-input text-xs"
            />
          </div>
        )}

        {mode === "mood" && (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {presetsQuery.data?.moods.map((m) => {
                const active = mood === m.code;
                return (
                  <button
                    key={m.code}
                    type="button"
                    onClick={() => setMood(m.code)}
                    className={clsx(
                      "flex items-center gap-2 rounded-2xl border px-3 py-2.5 text-left text-xs font-bold transition-colors",
                      active
                        ? "border-[var(--brand)] bg-[var(--brand-soft)] text-[var(--brand)]"
                        : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-primary)]",
                    )}
                  >
                    <span className="text-base">{m.emoji}</span>
                    <span>{m.label}</span>
                  </button>
                );
              })}
            </div>
            <input
              type="text"
              maxLength={120}
              value={moodNote}
              onChange={(e) => setMoodNote(e.target.value)}
              placeholder="오늘 한 줄 메모 (선택)"
              className="guna-input text-xs"
            />
          </div>
        )}

        <div className="flex gap-2">
          <button
            type="button"
            disabled={generateMutation.isPending}
            onClick={() => {
              setRerollNonce(0);
              generateMutation.mutate(0);
            }}
            className="guna-btn-primary h-11 flex-1 text-sm"
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            {generateMutation.isPending ? "번호 뽑는 중..." : "행운 번호 5게임 뽑기"}
          </button>
          {generateMutation.data && (
            <button
              type="button"
              disabled={generateMutation.isPending}
              onClick={() => {
                const next = rerollNonce + 1;
                setRerollNonce(next);
                generateMutation.mutate(next);
              }}
              className="guna-btn-secondary h-11 px-4 text-xs"
              aria-label="다시 굴리기"
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              다시
            </button>
          )}
        </div>
      </section>

      {generateMutation.isError && <ErrorBanner error={generateMutation.error} />}

      {generateMutation.data && (
        <section className="guna-card space-y-4 p-4 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <Badge tone="sky">제 {generateMutation.data.target_round}회 추천</Badge>
              <h3 className="mt-2 text-lg font-extrabold text-[var(--text-primary)]">
                {generateMutation.data.headline}
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
                {generateMutation.data.story}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setOmrOpen(true)}
                className="guna-btn-primary h-9 px-3.5 text-xs"
              >
                <LayoutGrid className="h-3.5 w-3.5" aria-hidden="true" />
                실전 OMR 1:1 마킹 뷰
              </button>
              <button
                type="button"
                onClick={() => {
                  void handleCopyGames();
                }}
                className="guna-btn-secondary h-9 px-3 text-xs"
              >
                {copiedAll ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                    복사됨
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                    전체 번호 복사
                  </>
                )}
              </button>
            </div>
          </div>

          {generateMutation.data.saju_profile && (
            <div className="guna-subtle space-y-3 p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-2 font-mono font-bold text-[var(--text-primary)]">
                  <span>연주 {generateMutation.data.saju_profile.year_pillar}</span>
                  <span>월주 {generateMutation.data.saju_profile.month_pillar}</span>
                  <span>일주 {generateMutation.data.saju_profile.day_pillar}</span>
                  {generateMutation.data.saju_profile.hour_pillar && (
                    <span>시주 {generateMutation.data.saju_profile.hour_pillar}</span>
                  )}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <Badge tone="sky">
                    강한 기운: {generateMutation.data.saju_profile.dominant_element}
                  </Badge>
                  <Badge tone="emerald">
                    보완 기운: {generateMutation.data.saju_profile.balancing_element}
                  </Badge>
                </div>
              </div>

              {/* Five elements distribution bars */}
              <div className="grid grid-cols-5 gap-2">
                {FIVE_ELEMENTS.map((el) => {
                  const counts = generateMutation.data.saju_profile?.element_counts ?? {};
                  const maxVal = Math.max(1, ...Object.values(counts));
                  const val = counts[el.key] ?? 0;
                  const pct = Math.round((val / maxVal) * 100);
                  return (
                    <div key={el.key} className="space-y-1 text-center">
                      <div className="flex h-12 items-end justify-center rounded-lg bg-[var(--bg-surface)] p-1">
                        <div
                          className={clsx("w-full rounded-sm transition-all", el.barClass)}
                          style={{ height: `${Math.max(val > 0 ? 18 : 6, pct)}%` }}
                        />
                      </div>
                      <p className="text-[10px] font-bold text-[var(--text-secondary)]">
                        {el.label}
                      </p>
                      <p className="font-mono text-[10px] font-extrabold text-[var(--text-primary)] tabular-nums">
                        {val}
                      </p>
                    </div>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <span className="font-semibold text-[var(--text-secondary)]">행운 끝수</span>
                {generateMutation.data.saju_profile.lucky_digits.map((digit) => (
                  <span
                    key={`digit-${digit}`}
                    className="inline-flex h-6 min-w-6 items-center justify-center rounded-full bg-[var(--brand-soft)] px-2 font-mono text-[11px] font-extrabold text-[var(--brand)] tabular-nums"
                  >
                    {digit}
                  </span>
                ))}
              </div>
              <p className="text-[var(--text-secondary)]">
                {generateMutation.data.saju_profile.summary}
              </p>
            </div>
          )}

          <div className="space-y-2.5">
            {generateMutation.data.games.map((game, idx) => {
              const gaugePct = getCrowdingGaugePct(game.predicted_crowding_ratio);
              const lowCrowding = game.predicted_crowding_ratio < 0.95;
              return (
                <div
                  key={`${String.fromCharCode(65 + idx)}-${game.numbers.join("-")}`}
                  className="guna-subtle space-y-2.5 p-3.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-[var(--text-muted)]">
                        {String.fromCharCode(65 + idx)}
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {game.numbers.map((n) => (
                          <LottoBall key={n} number={n} size="sm" />
                        ))}
                      </div>
                    </div>
                    <Badge tone={lowCrowding ? "emerald" : "amber"}>
                      {game.crowding_label} ({game.predicted_crowding_ratio.toFixed(2)}x)
                    </Badge>
                  </div>

                  {/* Crowding gauge bar */}
                  <div className="space-y-1">
                    <div className="flex items-center justify-between text-[10px] font-semibold text-[var(--text-muted)]">
                      <span>독식 유리 (0.5x)</span>
                      <span>평균 (1.0x)</span>
                      <span>혼잡 (1.5x)</span>
                    </div>
                    <div className="relative h-2 overflow-hidden rounded-full bg-[var(--bg-surface)]">
                      <div
                        className={clsx(
                          "h-full rounded-full transition-all",
                          lowCrowding ? "bg-emerald-500" : "bg-amber-500",
                        )}
                        style={{ width: `${gaugePct}%` }}
                      />
                      <span
                        className="absolute top-0 bottom-0 left-1/2 w-0.5 bg-[var(--text-muted)]/40"
                        aria-hidden="true"
                      />
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge tone="slate">합계 {game.total_sum}</Badge>
                    <Badge tone="slate">
                      홀{game.odd_count} : 짝{6 - game.odd_count}
                    </Badge>
                    <Badge tone="slate">고번호 {game.high_number_count}개</Badge>
                  </div>

                  {game.reasons.length > 0 && (
                    <p className="text-[11px] text-[var(--text-secondary)]">
                      {game.reasons.join(" · ")}
                    </p>
                  )}
                </div>
              );
            })}
          </div>

          <p className="text-[11px] text-[var(--text-muted)]">{generateMutation.data.disclaimer}</p>
        </section>
      )}

      {generateMutation.data && (
        <OmrSlipView
          open={omrOpen}
          onClose={() => setOmrOpen(false)}
          games={generateMutation.data.games.map((g) => g.numbers)}
          title={`제 ${generateMutation.data.target_round}회 럭키 OMR 마킹 뷰`}
        />
      )}
    </div>
  );
}
