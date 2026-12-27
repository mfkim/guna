export type AdPlacement = "qr_result" | "timemachine_result" | "home_bottom";

const PLACEMENT_COPY: Record<AdPlacement, { tag: string; message: string }> = {
  qr_result: {
    tag: "스폰서 영역",
    message: "당첨 확인을 방해하지 않는 네이티브 파트너 슬롯 (2027 런칭 준비 중)",
  },
  timemachine_result: {
    tag: "스폰서 영역",
    message: "공유 카드 하단에 자연스럽게 노출되는 제휴 배너 슬롯",
  },
  home_bottom: {
    tag: "파트너 슬롯",
    message: "팝업 없이 깔끔하게 운영되는 구나 비침해 광고 영역",
  },
};

export function AdSlot({ placement }: { placement: AdPlacement }) {
  const enabled = import.meta.env.VITE_AD_SLOT_ENABLED === "true";
  const copy = PLACEMENT_COPY[placement];

  if (enabled) {
    return (
      <aside
        aria-label="광고"
        data-ad-placement={placement}
        className="guna-subtle flex min-h-[72px] items-center justify-center border-dashed px-4 py-3 text-center text-xs text-[var(--text-muted)]"
      >
        <div className="flex flex-col items-center gap-1">
          <span className="rounded-full bg-[var(--bg-surface)] px-2 py-0.5 text-[10px] font-bold tracking-wide text-[var(--text-muted)]">
            AD
          </span>
          <span>{copy.message}</span>
        </div>
      </aside>
    );
  }

  return (
    <aside
      aria-label="파트너 슬롯 안내"
      data-ad-placement={placement}
      className="flex min-h-[44px] items-center justify-between gap-2 rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)]/70 px-3.5 py-2 text-[11px] text-[var(--text-muted)]"
    >
      <span className="inline-flex shrink-0 items-center rounded-full bg-[var(--bg-surface)] px-2 py-0.5 text-[10px] font-bold text-[var(--text-secondary)]">
        {copy.tag}
      </span>
      <span className="truncate">{copy.message}</span>
    </aside>
  );
}
