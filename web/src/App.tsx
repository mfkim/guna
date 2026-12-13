import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import {
  type Activity,
  BarChart3,
  BookCheck,
  Compass,
  FlaskConical,
  MapPin,
  Sparkles,
} from "lucide-react";
import { Suspense, lazy, useState } from "react";
import { api, unwrap } from "./api/client";
import { LoadingBlock } from "./components/UiPrimitives";
import { OverviewTab } from "./features/OverviewTab";

const RecommendTab = lazy(() =>
  import("./features/RecommendTab").then((m) => ({ default: m.RecommendTab })),
);
const PredictionsTab = lazy(() =>
  import("./features/PredictionsTab").then((m) => ({ default: m.PredictionsTab })),
);
const BacktestTab = lazy(() =>
  import("./features/BacktestTab").then((m) => ({ default: m.BacktestTab })),
);
const RetailersTab = lazy(() =>
  import("./features/RetailersTab").then((m) => ({ default: m.RetailersTab })),
);

type TabId = "overview" | "recommend" | "predictions" | "backtest" | "retailers";

const TABS: ReadonlyArray<{
  id: TabId;
  label: string;
  icon: typeof Activity;
}> = [
  { id: "overview", label: "회차 · 무작위성 개요", icon: Compass },
  { id: "recommend", label: "안티크라우딩 랩", icon: Sparkles },
  { id: "predictions", label: "예측 원장 · 채점", icon: BookCheck },
  { id: "backtest", label: "워크포워드 백테스트", icon: FlaskConical },
  { id: "retailers", label: "전국 명당 지도", icon: MapPin },
];

export function App() {
  const [activeTab, setActiveTab] = useState<TabId>("overview");

  const healthQuery = useQuery({
    queryKey: ["health", "ready"],
    queryFn: async () => unwrap(await api.GET("/health/ready")),
    retry: 1,
    refetchInterval: 30_000,
  });

  const latestRound = healthQuery.data?.latest_round ?? null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-sky-500 to-emerald-500 text-slate-950 shadow-lg shadow-sky-500/20">
              <BarChart3 className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold tracking-tight text-white">
                  LOTTO 6/45 QUANT LAB
                </span>
                <span className="rounded-md border border-slate-700/80 bg-slate-900 px-1.5 py-0.5 font-mono text-[11px] text-slate-400">
                  OpenAPI 3.1
                </span>
              </div>
              <p className="text-xs text-slate-400">
                판매액 정규화 안티크라우딩 &amp; 통계 검증 대시보드
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 rounded-full border border-slate-800 bg-slate-900/90 px-3 py-1.5 text-xs">
            <span
              className={clsx(
                "h-2 w-2 rounded-full",
                healthQuery.isSuccess
                  ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]"
                  : healthQuery.isLoading
                    ? "animate-pulse bg-amber-400"
                    : "bg-rose-500",
              )}
            />
            {healthQuery.isSuccess ? (
              <span className="font-mono text-slate-300 tabular-nums">
                API CONNECTED · 최신 {latestRound ?? 0}회
              </span>
            ) : healthQuery.isLoading ? (
              <span className="text-slate-400">백엔드 연결 확인 중...</span>
            ) : (
              <span className="text-rose-300">API 오프라인 (18000 포트 확인)</span>
            )}
          </div>
        </div>

        <nav
          aria-label="대시보드 섹션"
          className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-4 pb-2.5 sm:px-6"
        >
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const selected = tab.id === activeTab;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={clsx(
                  "inline-flex shrink-0 items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors",
                  selected
                    ? "bg-slate-800 text-white shadow-sm ring-1 ring-slate-700"
                    : "text-slate-400 hover:bg-slate-900 hover:text-slate-200",
                )}
              >
                <Icon className={clsx("h-4 w-4", selected ? "text-sky-400" : "text-slate-500")} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-7 sm:px-6">
        <Suspense fallback={<LoadingBlock label="화면 모듈을 불러오는 중..." />}>
          {activeTab === "overview" && <OverviewTab />}
          {activeTab === "recommend" && (
            <RecommendTab
              latestRound={latestRound}
              onNavigateToLedger={() => setActiveTab("predictions")}
            />
          )}
          {activeTab === "predictions" && <PredictionsTab latestRound={latestRound} />}
          {activeTab === "backtest" && <BacktestTab />}
          {activeTab === "retailers" && <RetailersTab />}
        </Suspense>
      </main>
    </div>
  );
}
