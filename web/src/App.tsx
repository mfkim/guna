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

const OverviewTab = lazy(() =>
  import("./features/OverviewTab").then((m) => ({ default: m.OverviewTab })),
);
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
    <div className="app-shell min-h-screen bg-slate-950 text-slate-100">
      <a className="skip-link" href="#main-content">
        본문으로 바로가기
      </a>

      <header className="app-header sticky top-0 z-30">
        <div className="mx-auto max-w-[1440px] px-4 sm:px-7">
          <div className="flex min-h-[76px] items-center justify-between gap-4">
            <button
              type="button"
              className="brand-lockup group flex min-w-0 items-center gap-3"
              aria-label="Lotto Quant Lab 홈"
              onClick={() => setActiveTab("overview")}
            >
              <span className="brand-mark">
                <BarChart3 aria-hidden="true" className="h-[21px] w-[21px]" strokeWidth={2.2} />
              </span>
              <span className="min-w-0">
                <span className="flex items-center gap-2">
                  <span className="brand-name">Lotto Quant Lab</span>
                  <span className="brand-edition">6 / 45</span>
                </span>
                <span className="brand-caption">데이터로 읽는 로또 분석</span>
              </span>
            </button>

            <output
              className={clsx(
                "service-status",
                healthQuery.isSuccess
                  ? "is-connected"
                  : healthQuery.isLoading
                    ? "is-checking"
                    : "is-offline",
              )}
              aria-live="polite"
            >
              <span className="status-indicator" aria-hidden="true" />
              <span className="status-copy">
                <span className="status-label">
                  {healthQuery.isSuccess
                    ? "데이터 연결됨"
                    : healthQuery.isLoading
                      ? "연결 확인 중"
                      : "연결할 수 없음"}
                </span>
                <span className="status-detail">
                  {healthQuery.isSuccess
                    ? `최신 ${latestRound ?? 0}회 기준`
                    : healthQuery.isLoading
                      ? "분석 데이터를 확인하고 있습니다"
                      : "API 서버 상태를 확인해 주세요"}
                </span>
              </span>
            </output>
          </div>

          <nav aria-label="대시보드 섹션" className="dashboard-nav">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const selected = tab.id === activeTab;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  aria-current={selected ? "page" : undefined}
                  className={clsx("nav-item", selected && "is-active")}
                >
                  <Icon aria-hidden="true" className="h-[17px] w-[17px]" strokeWidth={1.8} />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main
        id="main-content"
        className="mx-auto max-w-[1440px] px-4 pb-14 pt-7 sm:px-7 sm:pt-9"
        tabIndex={-1}
      >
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
