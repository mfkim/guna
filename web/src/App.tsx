import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import {
  ArrowRight,
  CheckCircle2,
  Database,
  Home,
  LogIn,
  Moon,
  QrCode,
  Sparkles,
  Sun,
  User,
  Users,
  XCircle,
} from "lucide-react";
import { useState } from "react";
import { api, unwrap } from "@/api/client";
import { AuthSheet } from "@/components/AuthSheet";
import { ProfileSheet } from "@/components/ProfileSheet";
import { useAuth } from "@/lib/auth";
import { useTheme } from "@/lib/theme";

type TabId = "home" | "ledger" | "community" | "pick";

const TABS: ReadonlyArray<{ id: TabId; label: string; icon: typeof Home }> = [
  { id: "home", label: "홈", icon: Home },
  { id: "ledger", label: "QR·가계부", icon: QrCode },
  { id: "community", label: "커뮤니티", icon: Users },
  { id: "pick", label: "번호 뽑기", icon: Sparkles },
];

export function App() {
  const { user, openAuthSheet, openProfileSheet } = useAuth();
  const { resolved, toggle } = useTheme();
  const [activeTab, setActiveTab] = useState<TabId>("home");

  const readyQuery = useQuery({
    queryKey: ["health", "ready"],
    queryFn: async () => unwrap(await api.GET("/health/ready")),
    retry: 1,
  });

  const pgVersion = readyQuery.data?.postgres_version;

  return (
    <div className="min-h-dvh bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      {/* Top sticky header */}
      <header className="sticky top-0 z-30 border-b border-[var(--border-default)] bg-[var(--bg-canvas)]/90 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-4xl items-center justify-between gap-3 px-4">
          <button
            type="button"
            onClick={() => setActiveTab("home")}
            className="flex items-center gap-2.5"
            aria-label="구나 홈"
          >
            <img src="/icon.svg" alt="" className="h-8 w-8 rounded-lg shadow-xs" />
            <span className="text-lg font-black tracking-tight">구나</span>
          </button>

          {/* Desktop 4-tab nav */}
          <nav aria-label="주요 메뉴" className="hidden items-center gap-1 md:flex">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const active = tab.id === activeTab;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  aria-current={active ? "page" : undefined}
                  className={clsx(
                    "inline-flex h-9 items-center gap-1.5 rounded-xl px-3.5 text-sm font-bold transition-colors",
                    active
                      ? "bg-[var(--brand-soft)] text-[var(--brand)]"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]",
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
              className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)]"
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
                onClick={openProfileSheet}
                aria-label="내 계정"
                className="inline-flex h-9 items-center gap-1.5 rounded-full border border-[var(--border-default)] bg-[var(--bg-surface)] py-1 pr-3 pl-1 text-xs font-bold"
              >
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#111827] text-xs font-black text-white">
                  {user.nickname.slice(0, 1)}
                </span>
                <span className="hidden max-w-[80px] truncate sm:inline">{user.nickname}</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={() => openAuthSheet()}
                className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-[var(--brand)] px-3 text-xs font-bold text-white"
              >
                <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
                <span>로그인</span>
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-4xl space-y-4 px-4 pt-5 pb-24 md:pb-12">
        {activeTab === "home" && (
          <>
            <section className="guna-card space-y-3 p-5 sm:p-6">
              <p className="text-xs font-bold text-[var(--brand)]">
                {user ? `${user.nickname}님, 반가워요` : "찍으면 기록되는 로또 가계부"}
              </p>
              <h1 className="text-2xl font-extrabold leading-snug tracking-tight sm:text-3xl">
                이번 주 번호는
                <br className="sm:hidden" /> 이거구나.
              </h1>
              <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
                복잡한 기능 없이 꼭 필요한 4가지 화면만 담았습니다.
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setActiveTab("ledger")}
                  className="inline-flex min-h-[46px] flex-1 items-center justify-center gap-2 rounded-2xl bg-[var(--brand)] px-5 text-sm font-extrabold text-white sm:flex-none"
                >
                  <QrCode className="h-4 w-4" aria-hidden="true" />
                  QR·가계부 열기
                </button>
                {!user && (
                  <button
                    type="button"
                    onClick={() => openAuthSheet("가입 30초 만에 나만의 가계부를 시작해 보세요.")}
                    className="inline-flex min-h-[46px] items-center justify-center gap-1.5 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] px-4 text-sm font-bold text-[var(--text-primary)]"
                  >
                    <User className="h-4 w-4" aria-hidden="true" />
                    로그인 · 가입
                  </button>
                )}
              </div>
            </section>

            <section className="guna-card space-y-3 p-5">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 text-sm font-bold">
                  <Database className="h-4 w-4 text-[var(--brand)]" aria-hidden="true" />
                  로컬 서버 · DB 상태
                </span>
                {readyQuery.isSuccess ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-[var(--success-soft)] px-2.5 py-1 text-xs font-bold text-[var(--success)]">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    연결됨
                  </span>
                ) : readyQuery.isError ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-[var(--danger-soft)] px-2.5 py-1 text-xs font-bold text-[var(--danger)]">
                    <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    연결 실패
                  </span>
                ) : (
                  <span className="text-xs font-medium text-[var(--text-muted)]">확인 중...</span>
                )}
              </div>
              <div className="grid grid-cols-2 gap-2.5 text-sm">
                <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                  <p className="text-xs text-[var(--text-muted)]">백엔드</p>
                  <p className="mt-1 font-bold">FastAPI (Python 3.15)</p>
                </div>
                <div className="rounded-xl bg-[var(--bg-subtle)] p-3">
                  <p className="text-xs text-[var(--text-muted)]">데이터베이스</p>
                  <p className="mt-1 font-bold">
                    {pgVersion ? `PostgreSQL ${pgVersion}` : "확인 중..."}
                  </p>
                </div>
              </div>
            </section>

            <section className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              {[
                {
                  id: "ledger" as const,
                  title: "QR · 가계부",
                  desc: "당첨 확인·세후 실수령액·기록",
                },
                {
                  id: "community" as const,
                  title: "커뮤니티",
                  desc: "인기글·당첨 인증·주간 배틀",
                },
                {
                  id: "pick" as const,
                  title: "번호 뽑기",
                  desc: "사주·기분·쏠림 회피 추천",
                },
              ].map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveTab(item.id)}
                  className="guna-card flex items-center justify-between gap-2 p-4 text-left"
                >
                  <div>
                    <p className="text-sm font-extrabold">{item.title}</p>
                    <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{item.desc}</p>
                  </div>
                  <ArrowRight
                    className="h-4 w-4 shrink-0 text-[var(--text-muted)]"
                    aria-hidden="true"
                  />
                </button>
              ))}
            </section>
          </>
        )}

        {activeTab === "ledger" && (
          <section className="guna-card space-y-2 p-6 text-center">
            <QrCode className="mx-auto h-8 w-8 text-[var(--brand)]" aria-hidden="true" />
            <h2 className="text-lg font-extrabold">QR · 가계부</h2>
            <p className="text-sm text-[var(--text-secondary)]">
              다음 단계(Step 4)에서 공식 로또 데이터 수집과 함께 모바일 카메라 QR 스캔·가계부를
              연결합니다.
            </p>
          </section>
        )}

        {activeTab === "community" && (
          <section className="guna-card space-y-2 p-6 text-center">
            <Users className="mx-auto h-8 w-8 text-[var(--brand)]" aria-hidden="true" />
            <h2 className="text-lg font-extrabold">커뮤니티</h2>
            <p className="text-sm text-[var(--text-secondary)]">
              인기글·당첨 인증 피드와 주간 예측 배틀이 이곳에 깔끔하게 들어옵니다.
            </p>
          </section>
        )}

        {activeTab === "pick" && (
          <section className="guna-card space-y-2 p-6 text-center">
            <Sparkles className="mx-auto h-8 w-8 text-[var(--brand)]" aria-hidden="true" />
            <h2 className="text-lg font-extrabold">번호 뽑기</h2>
            <p className="text-sm text-[var(--text-secondary)]">
              복잡한 차트 없이 1탭 번호 추천과 실전 OMR 마킹 뷰에 집중합니다.
            </p>
          </section>
        )}
      </main>

      {/* Mobile bottom 4-tab bar */}
      <nav
        aria-label="하단 내비게이션"
        className="fixed right-0 bottom-0 left-0 z-30 border-t border-[var(--border-default)] bg-[var(--bg-surface)]/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md md:hidden"
      >
        <div className="mx-auto grid max-w-md grid-cols-4 px-2 pt-1.5 pb-1">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = tab.id === activeTab;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                aria-current={active ? "page" : undefined}
                className={clsx(
                  "flex min-h-[52px] flex-col items-center justify-center gap-1 rounded-xl text-[11px] font-bold transition-colors",
                  active ? "text-[var(--brand)]" : "text-[var(--text-muted)]",
                )}
              >
                <Icon className={clsx("h-5 w-5", active && "stroke-[2.5]")} aria-hidden="true" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </nav>

      <AuthSheet />
      <ProfileSheet />
    </div>
  );
}
