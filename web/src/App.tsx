import { api, unwrap } from "@/api/client";
import { AuthModal } from "@/components/AuthModal";
import { BadgeAvatar } from "@/components/BadgeAvatar";
import { LegalFooter } from "@/components/LegalFooter";
import { LoadingBlock } from "@/components/UiPrimitives";
import { useAuth } from "@/lib/auth";
import { useLocalLedger } from "@/lib/localLedger";
import { useTheme } from "@/lib/theme";
import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import { BarChart3, Home, LogIn, Moon, QrCode, Sparkles, Sun, Users } from "lucide-react";
import { Suspense, lazy, useState } from "react";

const HomeTab = lazy(() => import("./features/HomeTab").then((m) => ({ default: m.HomeTab })));
const QrLedgerTab = lazy(() =>
  import("./features/QrLedgerTab").then((m) => ({ default: m.QrLedgerTab })),
);
const RecommendHubTab = lazy(() =>
  import("./features/RecommendHubTab").then((m) => ({ default: m.RecommendHubTab })),
);
const ExploreHubTab = lazy(() =>
  import("./features/ExploreHubTab").then((m) => ({ default: m.ExploreHubTab })),
);
const MyCommunityTab = lazy(() =>
  import("./features/MyCommunityTab").then((m) => ({ default: m.MyCommunityTab })),
);

type TabId = "home" | "qr" | "recommend" | "explore" | "my";

const TABS: ReadonlyArray<{
  id: TabId;
  label: string;
  icon: typeof Home;
}> = [
  { id: "home", label: "홈", icon: Home },
  { id: "qr", label: "QR·가계부", icon: QrCode },
  { id: "recommend", label: "추천", icon: Sparkles },
  { id: "explore", label: "통계·명당", icon: BarChart3 },
  { id: "my", label: "커뮤니티", icon: Users },
];

function readInitialPotCode(): string | null {
  if (typeof window === "undefined") return null;
  const raw = new URLSearchParams(window.location.search).get("pot");
  if (!raw) return null;
  const cleaned = raw.trim().toUpperCase();
  return /^[A-Z0-9]{6,16}$/.test(cleaned) ? cleaned : null;
}

export function App() {
  const { user, openAuthModal } = useAuth();
  const { resolved, toggle } = useTheme();
  const localLedger = useLocalLedger();
  const [initialPotCode] = useState<string | null>(() => readInitialPotCode());

  const [activeTab, setActiveTab] = useState<TabId>(() => (initialPotCode ? "my" : "home"));
  const [qrInitialMode, setQrInitialMode] = useState<"scan" | "manual" | "ledger">("scan");
  const [recInitialSub, setRecInitialSub] = useState<"lucky" | "anticrowding" | "predictions">(
    "lucky",
  );
  const [exploreInitialSub, setExploreInitialSub] = useState<
    "timemachine" | "nearby" | "overview" | "backtest" | "retailers"
  >("timemachine");
  const [myInitialSub, setMyInitialSub] = useState<"profile" | "feed" | "battle" | "pot">(() =>
    initialPotCode ? "pot" : "feed",
  );
  const [initialOpenPostId, setInitialOpenPostId] = useState<number | null>(null);
  const [initialFeedSort, setInitialFeedSort] = useState<"popular" | "latest">("popular");
  const [initialFeedCategory, setInitialFeedCategory] = useState<
    "all" | "win_cert" | "number_share" | "free"
  >("all");
  const [navSeq, setNavSeq] = useState(0);

  const healthQuery = useQuery({
    queryKey: ["health", "ready"],
    queryFn: async () => unwrap(await api.GET("/health/ready")),
    retry: 1,
    refetchInterval: 30_000,
  });

  const latestRound = healthQuery.data?.latest_round ?? null;

  function handleNavigate(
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
  ) {
    if (tab === "qr" && (sub === "scan" || sub === "manual" || sub === "ledger")) {
      setQrInitialMode(sub);
    } else if (tab === "recommend" && sub === "lucky") {
      setRecInitialSub("lucky");
    } else if (tab === "explore" && (sub === "timemachine" || sub === "nearby")) {
      setExploreInitialSub(sub);
    } else if (
      tab === "my" &&
      (sub === "profile" || sub === "feed" || sub === "battle" || sub === "pot")
    ) {
      setMyInitialSub(sub);
      if (sub === "feed") {
        setInitialOpenPostId(null);
      }
    }
    setNavSeq((s) => s + 1);
    setActiveTab(tab);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleOpenPost(
    postId: number,
    options?: {
      sort?: "popular" | "latest";
      category?: "all" | "win_cert" | "number_share" | "free";
    },
  ) {
    setMyInitialSub("feed");
    setInitialOpenPostId(postId);
    setInitialFeedSort(options?.sort ?? "popular");
    setInitialFeedCategory(options?.category ?? "all");
    setNavSeq((s) => s + 1);
    setActiveTab("my");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleOpenFeed(options?: {
    sort?: "popular" | "latest";
    category?: "all" | "win_cert" | "number_share" | "free";
  }) {
    setMyInitialSub("feed");
    setInitialOpenPostId(null);
    setInitialFeedSort(options?.sort ?? "popular");
    setInitialFeedCategory(options?.category ?? "all");
    setNavSeq((s) => s + 1);
    setActiveTab("my");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <a className="skip-link" href="#main-content">
        본문으로 바로가기
      </a>

      {/* Top Header */}
      <header className="guna-header sticky top-0 z-30">
        <div className="mx-auto flex h-14 max-w-[1160px] items-center justify-between gap-3 px-4 sm:h-16 sm:px-6">
          <button
            type="button"
            onClick={() => setActiveTab("home")}
            className="flex items-center gap-2.5 text-left"
            aria-label="구나 홈"
          >
            <img src="/icon.svg" alt="" className="h-8 w-8 rounded-xl shadow-xs" />
            <span className="leading-none">
              <span className="block text-[17px] font-black tracking-tight text-[var(--text-primary)]">
                구나
              </span>
              <span className="hidden text-[10px] font-medium text-[var(--text-muted)] sm:block">
                내 손안의 로또 가계부
              </span>
            </span>
          </button>

          {/* Desktop 5-tab navigation */}
          <nav aria-label="주요 메뉴" className="hidden items-center gap-1 md:flex">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const selected = tab.id === activeTab;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  aria-current={selected ? "page" : undefined}
                  className={clsx(
                    "inline-flex h-9 items-center gap-1.5 rounded-xl px-3 text-xs font-bold transition-colors",
                    selected
                      ? "bg-[var(--brand-soft)] text-[var(--brand)]"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]",
                  )}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Right actions */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggle}
              aria-label={resolved === "dark" ? "라이트 모드로 전환" : "다크 모드로 전환"}
              className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]"
            >
              {resolved === "dark" ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
            </button>

            {user ? (
              <button
                type="button"
                onClick={() => handleNavigate("my", "profile")}
                aria-label="내 프로필"
                className="flex items-center gap-1.5 rounded-full border border-[var(--border-default)] bg-[var(--bg-surface)] py-1 pr-2.5 pl-1 text-xs font-bold text-[var(--text-primary)]"
              >
                <BadgeAvatar
                  nickname={user.nickname}
                  avatarUrl={user.avatar_url}
                  frameCode={user.badge.frame_code}
                  size="sm"
                />
                <span className="hidden max-w-[80px] truncate sm:inline">{user.nickname}</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={() => openAuthModal()}
                className="guna-btn-primary h-9 px-3 text-xs"
              >
                <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
                <span>로그인</span>
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto max-w-[1160px] px-4 pt-4 pb-24 sm:px-6 sm:pt-6 md:pb-12"
      >
        <Suspense fallback={<LoadingBlock label="화면을 불러오는 중..." />}>
          {activeTab === "home" && (
            <HomeTab
              localSummary={localLedger.summary}
              onNavigate={handleNavigate}
              onOpenPost={handleOpenPost}
              onOpenFeed={handleOpenFeed}
            />
          )}
          {activeTab === "qr" && (
            <QrLedgerTab
              key={`qr-${qrInitialMode}-${navSeq}`}
              initialMode={qrInitialMode}
              latestRound={latestRound}
              localLedger={localLedger}
            />
          )}
          {activeTab === "recommend" && (
            <RecommendHubTab
              key={`rec-${recInitialSub}-${navSeq}`}
              initialSub={recInitialSub}
              latestRound={latestRound}
            />
          )}
          {activeTab === "explore" && (
            <ExploreHubTab
              key={`exp-${exploreInitialSub}-${navSeq}`}
              initialSub={exploreInitialSub}
            />
          )}
          {activeTab === "my" && (
            <MyCommunityTab
              key={`my-${myInitialSub}-${navSeq}`}
              localSummary={localLedger.summary}
              latestRound={latestRound}
              initialSub={myInitialSub}
              initialPotCode={initialPotCode}
              initialOpenPostId={initialOpenPostId}
              initialFeedSort={initialFeedSort}
              initialFeedCategory={initialFeedCategory}
              onGoToLedger={() => handleNavigate("qr", "ledger")}
              onGoToQrScan={() => handleNavigate("qr", "scan")}
            />
          )}
        </Suspense>
        <LegalFooter />
      </main>

      {/* Mobile Bottom 5-Tab Navigation */}
      <nav
        aria-label="하단 내비게이션"
        className="guna-bottom-nav fixed right-0 bottom-0 left-0 z-30 md:hidden"
      >
        <div className="mx-auto grid max-w-md grid-cols-5 px-1 pt-1.5">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const selected = tab.id === activeTab;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                aria-current={selected ? "page" : undefined}
                className={clsx(
                  "flex min-h-[48px] flex-col items-center justify-center gap-0.5 rounded-xl text-[10px] font-bold transition-colors",
                  selected ? "text-[var(--brand)]" : "text-[var(--text-muted)]",
                )}
              >
                <Icon className={clsx("h-5 w-5", selected && "stroke-[2.5]")} aria-hidden="true" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </nav>

      <AuthModal />
    </div>
  );
}
