import { clsx } from "clsx";
import { ShieldCheck, X } from "lucide-react";
import { useEffect, useState } from "react";

type PolicyTab = "terms" | "privacy" | "responsible";

const POLICY_TABS: ReadonlyArray<{ id: PolicyTab; label: string }> = [
  { id: "terms", label: "이용약관" },
  { id: "privacy", label: "개인정보처리방침" },
  { id: "responsible", label: "건전성·면책 고지" },
];

export function LegalFooter() {
  const [openTab, setOpenTab] = useState<PolicyTab | null>(null);

  useEffect(() => {
    if (openTab === null) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpenTab(null);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [openTab]);

  return (
    <>
      <footer className="mt-8 border-t border-[var(--border-default)] pt-5 pb-2 text-center text-[11px] leading-relaxed text-[var(--text-muted)]">
        <p className="font-semibold text-[var(--text-secondary)]">
          구나 (guna) by kmgu · 내 손안의 로또 가계부
        </p>
        <p className="mt-1">
          동행복권 공식 서비스가 아니며 복권 판매·대리구매를 제공하지 않습니다.
          <br className="sm:hidden" /> 모든 조합의 1등 당첨 확률은 1/8,145,060으로 동일합니다.
        </p>
        <p className="mt-0.5">
          만 19세 미만 이용 제한 · 도박문제 상담전화{" "}
          <a
            href="tel:1336"
            className="font-semibold text-[var(--text-secondary)] underline underline-offset-2"
          >
            1336
          </a>{" "}
          (한국도박문제예방치유원)
        </p>

        <div className="mt-3 flex flex-wrap items-center justify-center gap-x-4 gap-y-1.5">
          {POLICY_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setOpenTab(tab.id)}
              className="font-semibold text-[var(--text-secondary)] underline-offset-2 hover:text-[var(--brand)] hover:underline"
            >
              {tab.label}
            </button>
          ))}
        </div>
        <p className="mt-2.5 text-[10px] opacity-80">© 2027 구나 (guna). All rights reserved.</p>
      </footer>

      {openTab !== null && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/55 p-0 backdrop-blur-xs sm:items-center sm:p-4">
          <dialog
            open
            aria-label="구나 정책 및 고지 안내"
            className="guna-card relative m-0 max-h-[88vh] w-full max-w-lg overflow-y-auto rounded-b-none rounded-t-3xl p-5 text-[var(--text-primary)] shadow-2xl sm:rounded-3xl sm:p-6"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-2">
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-[var(--brand-soft)] text-[var(--brand)]">
                  <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                  <h2 className="text-base font-extrabold">정책 및 고지 안내</h2>
                  <p className="text-[11px] text-[var(--text-muted)]">시행일: 2027년 1월 1일</p>
                </div>
              </div>
              <button
                type="button"
                aria-label="닫기"
                onClick={() => setOpenTab(null)}
                className="rounded-xl p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>

            <div className="mt-4 grid grid-cols-3 gap-1 rounded-xl bg-[var(--bg-subtle)] p-1">
              {POLICY_TABS.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setOpenTab(tab.id)}
                  className={clsx(
                    "rounded-lg py-2 text-xs font-bold transition-colors",
                    openTab === tab.id
                      ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                      : "text-[var(--text-secondary)]",
                  )}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            <div className="mt-4 space-y-3 text-xs leading-relaxed text-[var(--text-secondary)]">
              {openTab === "terms" && (
                <>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">1. 서비스 성격</h3>
                    <p>
                      구나(guna)는 한국 로또 6/45 공개 추첨 데이터를 기반으로 한 QR 당첨 확인,
                      가계부 기록, 통계·무작위성 검정, 엔터테인먼트형 번호 추천 및 커뮤니티
                      서비스입니다. 복권의 판매·중개·대리구매를 제공하지 않습니다.
                    </p>
                  </section>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">
                      2. 무로그인 및 회원 기능
                    </h3>
                    <p>
                      QR 스캔, 로컬 가계부, 타임머신, 명당 레이더, 럭키 스튜디오는 로그인 없이
                      이용할 수 있습니다. 클라우드 백업, QR 당첨 인증 배지, 주간 예측 배틀 및
                      커뮤니티 글/댓글 작성에는 계정이 필요합니다.
                    </p>
                  </section>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">
                      3. 커뮤니티 이용 및 제한
                    </h3>
                    <p>
                      타인 비방, 불법 사설 도박·리딩방 홍보, 허위 당첨 주장 및 중복 인증 어뷰징
                      게시물은 사전 통지 없이 삭제되거나 이용이 제한될 수 있습니다.
                    </p>
                  </section>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">4. 면책 범위</h3>
                    <p>
                      실제 당첨 여부와 최종 당첨금은 반드시 동행복권 공식 발표 및 지급처(농협은행
                      또는 판매점)를 통해 확인해야 하며, 구나가 표시하는 세후 예상액·통계 정보는
                      참고용입니다.
                    </p>
                  </section>
                </>
              )}

              {openTab === "privacy" && (
                <>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">1. 수집 항목</h3>
                    <p>
                      비로그인 이용 시 서버에 개인 식별 정보를 저장하지 않으며 가계부·테마·최근 방문
                      팟은 브라우저 localStorage에만 보관됩니다. 회원가입/로그인 시 이메일, 닉네임,
                      암호화된 비밀번호(Argon2id) 또는 소셜 로그인 식별자(카카오/Google)를
                      수집합니다.
                    </p>
                  </section>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">2. 이용 목적</h3>
                    <p>
                      기기 간 가계부 백업·동기화, QR 복권 중복 인증 방지(SHA-256 해시), 당첨 인증
                      배지·칭호 부여, 주간 예측 배틀 집계 및 커뮤니티 서비스 제공에만 사용합니다.
                    </p>
                  </section>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">3. 보관 기간 및 파기</h3>
                    <p>
                      회원 탈퇴 또는 삭제 요청 시 계정 정보와 관련 개인 데이터를 지체 없이
                      파기합니다(법령상 보존 의무가 있는 경우 해당 기간 제외).
                    </p>
                  </section>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">
                      4. 제3자 제공 및 위치·카메라 권한
                    </h3>
                    <p>
                      이용자의 개인정보를 제3자에게 판매하거나 무단 제공하지 않습니다. 카메라(QR
                      스캔)와 위치(내 주변 명당) 권한은 브라우저 내에서 해당 기능 사용 시에만
                      요청되며 서버에 원본 영상이나 이동 경로를 저장하지 않습니다.
                    </p>
                  </section>
                </>
              )}

              {openTab === "responsible" && (
                <>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">
                      1. 확률 독립성 및 통계 고지
                    </h3>
                    <p>
                      로또 6/45의 모든 6개 조합은 1등 당첨 확률이 1/8,145,060으로 완전히 동일합니다.
                      안티크라우딩(독식 지수)과 럭키 스튜디오(사주·꿈·기분)는 당첨 확률을 높이지
                      않으며, 예상 분할 배수 진단 및 재미 목적의 기능입니다.
                    </p>
                  </section>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">2. 비공식 서비스 안내</h3>
                    <p>
                      구나(guna)는 동행복권 및 복권위원회와 제휴되지 않은 독립 서비스입니다. 모든
                      당첨 데이터는 공개 추첨 정보를 기반으로 집계·표시됩니다.
                    </p>
                  </section>
                  <section className="space-y-1">
                    <h3 className="font-bold text-[var(--text-primary)]">
                      3. 건전한 복권 문화 · 상담 안내
                    </h3>
                    <p>
                      복권은 만 19세 미만은 구매할 수 없으며 소액의 건전한 오락으로 즐기시길
                      권장합니다. 과몰입이 걱정된다면 한국도박문제예방치유원 헬프라인(국번없이 1336,
                      24시간 무료 상담)을 이용해 주세요.
                    </p>
                  </section>
                </>
              )}
            </div>
          </dialog>
        </div>
      )}
    </>
  );
}
