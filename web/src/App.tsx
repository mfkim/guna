import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Database, Moon, Sun, XCircle } from "lucide-react";
import { useState } from "react";
import { api, unwrap } from "@/api/client";
import { useTheme } from "@/lib/theme";

export function App() {
  const { resolved, toggle } = useTheme();
  const [sampleText, setSampleText] = useState("");

  const readyQuery = useQuery({
    queryKey: ["health", "ready"],
    queryFn: async () => unwrap(await api.GET("/health/ready")),
    retry: 1,
  });

  const pgVersion = readyQuery.data?.postgres_version;

  return (
    <div className="min-h-dvh bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <header className="sticky top-0 z-10 border-b border-[var(--border-default)] bg-[var(--bg-canvas)]/90 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-lg items-center justify-between px-4">
          <span className="text-xl font-black tracking-tight text-[var(--text-primary)]">구나</span>
          <button
            type="button"
            onClick={toggle}
            aria-label={resolved === "dark" ? "라이트 모드로 전환" : "다크 모드로 전환"}
            className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)]"
          >
            {resolved === "dark" ? (
              <Sun className="h-5 w-5" aria-hidden="true" />
            ) : (
              <Moon className="h-5 w-5" aria-hidden="true" />
            )}
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-lg space-y-4 px-4 py-6">
        <section className="guna-card space-y-2 p-5">
          <h1 className="text-2xl font-extrabold leading-snug tracking-tight">
            구나, 새로 시작합니다.
          </h1>
          <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
            불필요한 군더더기 없이 빠르고 편한 모바일 환경 위에서 하나씩 차근차근 만들어 갑니다.
          </p>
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

        <section className="guna-card space-y-2.5 p-5">
          <label htmlFor="zoom-check-input" className="block text-sm font-bold">
            모바일 입력창 확대 방지 확인
          </label>
          <p className="text-xs text-[var(--text-secondary)]">
            모든 입력창을 16px 이상으로 고정해 모바일 터치 시 화면 배율이 흔들리지 않습니다.
          </p>
          <input
            id="zoom-check-input"
            type="text"
            value={sampleText}
            onChange={(e) => setSampleText(e.target.value)}
            placeholder="터치해서 입력해 보세요"
            className="guna-input"
          />
        </section>
      </main>
    </div>
  );
}
