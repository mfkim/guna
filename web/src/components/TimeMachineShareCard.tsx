import {
  type TimeMachineResult,
  buildTimeMachineShareText,
  canvasToPngBlob,
  renderTimeMachineCardToCanvas,
} from "@/lib/shareCard";
import { Check, Copy, Download, Share2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export function TimeMachineShareCard({
  data,
  open,
  onClose,
}: {
  data: TimeMachineResult;
  open: boolean;
  onClose: () => void;
}) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [rendered, setRendered] = useState(false);
  const [copied, setCopied] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !canvasRef.current) return;
    const ok = renderTimeMachineCardToCanvas(canvasRef.current, data);
    setRendered(ok);
    setStatusMsg(null);
  }, [open, data]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const fileName = `guna-timemachine-${data.numbers.join("-")}.png`;
  const shareText = buildTimeMachineShareText(data);

  async function handleDownload() {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const blob = await canvasToPngBlob(canvas);
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = fileName;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    setStatusMsg("PNG 이미지를 저장했어요.");
  }

  async function handleCopyText() {
    try {
      await navigator.clipboard?.writeText(shareText);
      setCopied(true);
      setStatusMsg("요약 텍스트를 클립보드에 복사했어요.");
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setStatusMsg("복사에 실패했어요. 다시 시도해 주세요.");
    }
  }

  async function handleShare() {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const blob = await canvasToPngBlob(canvas);
    const nav = navigator as Navigator & {
      canShare?: (data: ShareData) => boolean;
    };
    if (blob && typeof nav.share === "function") {
      const file = new File([blob], fileName, { type: "image/png" });
      if (!nav.canShare || nav.canShare({ files: [file] })) {
        try {
          await nav.share({
            title: "구나 내 번호 타임머신",
            text: shareText,
            files: [file],
          });
          setStatusMsg("공유를 완료했어요.");
          return;
        } catch (err) {
          if (err instanceof DOMException && err.name === "AbortError") {
            return;
          }
        }
      }
    }
    await handleDownload();
    await handleCopyText();
    setStatusMsg("이미지 저장과 요약 텍스트 복사를 완료했어요. 단톡방에 붙여넣어 보세요.");
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-3 backdrop-blur-xs sm:p-6">
      <dialog
        open
        aria-label="타임머신 공유 카드"
        className="relative m-0 max-h-[92vh] w-full max-w-md overflow-y-auto rounded-3xl border border-[var(--border-strong)] bg-[var(--bg-surface)] p-4 text-[var(--text-primary)] shadow-2xl sm:p-5"
      >
        <div className="flex items-start justify-between gap-2">
          <div>
            <h3 className="text-base font-extrabold text-[var(--text-primary)]">
              타임머신 공유 카드
            </h3>
            <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
              고화질(1080×1350) 카드로 저장하거나 단톡방에 바로 공유해 보세요.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="닫기"
            className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 overflow-hidden rounded-2xl border border-[var(--border-default)] bg-slate-900">
          <canvas
            ref={canvasRef}
            className="block h-auto w-full"
            aria-label={`구나 내 번호 타임머신 결과 카드 (${data.numbers.join(", ")})`}
          />
          {!rendered && (
            <div className="p-6 text-center text-xs text-slate-300">
              이 환경에서는 이미지 미리보기를 지원하지 않습니다. 텍스트 복사를 이용해 주세요.
            </div>
          )}
        </div>

        {statusMsg && (
          <p className="mt-2.5 text-center text-xs font-semibold text-emerald-600 dark:text-emerald-400">
            {statusMsg}
          </p>
        )}

        <div className="mt-4 grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => {
              void handleShare();
            }}
            className="guna-btn-primary col-span-2 h-11 text-sm"
          >
            <Share2 className="h-4 w-4" aria-hidden="true" />
            이미지 카드 공유하기
          </button>
          <button
            type="button"
            onClick={() => {
              void handleDownload();
            }}
            className="guna-btn-secondary h-10 text-xs"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            PNG 저장
          </button>
          <button
            type="button"
            onClick={() => {
              void handleCopyText();
            }}
            className="guna-btn-secondary h-10 text-xs"
          >
            {copied ? (
              <>
                <Check className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                복사 완료
              </>
            ) : (
              <>
                <Copy className="h-4 w-4" aria-hidden="true" />
                요약 복사
              </>
            )}
          </button>
        </div>
      </dialog>
    </div>
  );
}
