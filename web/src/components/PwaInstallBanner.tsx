import { Download, Share, X } from "lucide-react";
import { useEffect, useState } from "react";

const DISMISS_KEY = "guna_pwa_banner_dismissed";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

function isStandaloneMode(): boolean {
  if (typeof window === "undefined") return false;
  const nav = window.navigator as Navigator & { standalone?: boolean };
  return window.matchMedia?.("(display-mode: standalone)").matches || nav.standalone === true;
}

function isIosSafari(): boolean {
  if (typeof navigator === "undefined") return false;
  const ua = navigator.userAgent;
  const isIos = /iPad|iPhone|iPod/.test(ua);
  const isWebKit = /WebKit/.test(ua) && !/CriOS|FxiOS|EdgiOS/.test(ua);
  return isIos && isWebKit;
}

export function PwaInstallBanner() {
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [showIosGuide, setShowIosGuide] = useState(false);
  const [dismissed, setDismissed] = useState(true);

  useEffect(() => {
    try {
      if (window.localStorage.getItem(DISMISS_KEY) === "1") return;
    } catch {
      return;
    }
    if (isStandaloneMode()) return;
    setDismissed(false);

    if (isIosSafari()) {
      setShowIosGuide(true);
    }

    const handleBeforeInstall = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
    };
    const handleInstalled = () => {
      setDeferredPrompt(null);
      setDismissed(true);
    };

    window.addEventListener("beforeinstallprompt", handleBeforeInstall);
    window.addEventListener("appinstalled", handleInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", handleBeforeInstall);
      window.removeEventListener("appinstalled", handleInstalled);
    };
  }, []);

  function handleDismiss() {
    setDismissed(true);
    try {
      window.localStorage.setItem(DISMISS_KEY, "1");
    } catch {
      // ignore storage errors
    }
  }

  async function handleInstall() {
    if (!deferredPrompt) return;
    await deferredPrompt.prompt();
    const { outcome } = await deferredPrompt.userChoice;
    if (outcome === "accepted") {
      setDismissed(true);
    }
    setDeferredPrompt(null);
  }

  if (dismissed || (!deferredPrompt && !showIosGuide)) {
    return null;
  }

  return (
    <section
      aria-label="앱 설치 안내"
      className="guna-card flex items-center justify-between gap-3 border-[var(--brand-border)] bg-[var(--brand-soft)] px-4 py-3"
    >
      <div className="flex min-w-0 items-center gap-3">
        <img src="/icon.svg" alt="" className="h-9 w-9 shrink-0 rounded-xl shadow-xs" />
        <div className="min-w-0">
          <p className="truncate text-xs font-extrabold text-[var(--text-primary)]">
            홈 화면에 구나 앱 추가
          </p>
          <p className="mt-0.5 text-[11px] text-[var(--text-secondary)]">
            {deferredPrompt ? (
              "복권 살 때·확인할 때 1초 만에 바로 실행하세요."
            ) : (
              <span className="inline-flex flex-wrap items-center gap-1">
                Safari 하단 <Share className="inline h-3 w-3" aria-hidden="true" /> → ‘홈 화면에
                추가’를 눌러보세요.
              </span>
            )}
          </p>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-1.5">
        {deferredPrompt && (
          <button
            type="button"
            onClick={() => {
              void handleInstall();
            }}
            className="guna-btn-primary h-8 px-3 text-xs"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            설치
          </button>
        )}
        <button
          type="button"
          onClick={handleDismiss}
          aria-label="설치 안내 닫기"
          className="inline-flex h-8 w-8 items-center justify-center rounded-xl text-[var(--text-muted)] hover:bg-[var(--bg-surface)] hover:text-[var(--text-primary)]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    </section>
  );
}
