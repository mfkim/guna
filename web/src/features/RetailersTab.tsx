import { api, unwrap } from "@/api/client";
import type { components } from "@/api/schema";
import { Badge, ErrorBanner, LoadingBlock, SectionCard, StatCard } from "@/components/UiPrimitives";
import { PURCHASE_TYPE_LABELS, formatCompactKrw, formatNumber, formatPct } from "@/lib/format";
import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import L from "leaflet";
import { AlertCircle, MapPin, Phone, Store, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

type MapPoint = components["schemas"]["RetailerMapPoint"];

function RetailerLeafletMap({
  points,
  selectedId,
  onSelect,
}: {
  points: MapPoint[];
  selectedId: string | null;
  onSelect: (retailerId: string) => void;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [36.35, 127.85],
      zoom: 7,
      zoomControl: true,
    });
    L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      maxZoom: 18,
    }).addTo(map);
    layerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      layerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerRef.current;
    const map = mapRef.current;
    if (!group || !map) return;

    group.clearLayers();
    const bounds: [number, number][] = [];

    for (const pt of points) {
      const isSelected = pt.retailer_id === selectedId;
      const radius = Math.min(18, 5 + Math.sqrt(Math.max(1, pt.rank1_wins)) * 2.5);
      const color = isSelected
        ? "#fbbf24"
        : pt.rank1_wins >= 10
          ? "#f43f5e"
          : pt.rank1_wins >= 3
            ? "#38bdf8"
            : "#10b981";

      const marker = L.circleMarker([pt.latitude, pt.longitude], {
        radius,
        color: isSelected ? "#ffffff" : color,
        weight: isSelected ? 2.5 : 1.2,
        fillColor: color,
        fillOpacity: isSelected ? 0.95 : 0.72,
      });

      marker.bindTooltip(
        `<div style="font-size:12px"><strong>${pt.name}</strong><br/>1등 ${pt.rank1_wins}회 · 2등 ${pt.rank2_wins}회</div>`,
        { direction: "top", offset: [0, -6] },
      );
      marker.on("click", () => onSelect(pt.retailer_id));
      marker.addTo(group);
      bounds.push([pt.latitude, pt.longitude]);
    }

    if (bounds.length > 0 && bounds.length <= 200) {
      map.fitBounds(bounds, { padding: [32, 32], maxZoom: 12 });
    }
  }, [points, selectedId, onSelect]);

  return (
    <div
      ref={containerRef}
      className="h-[440px] w-full overflow-hidden rounded-xl border border-slate-800 bg-slate-950"
    />
  );
}

export function RetailersTab() {
  const [region, setRegion] = useState<string>("");
  const [minRank1, setMinRank1] = useState<number>(3);
  const [rankMode, setRankMode] = useState<"all" | "recent">("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const summaryQuery = useQuery({
    queryKey: ["retailers", "summary", region],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/retailers/summary", {
          params: { query: { region: region || undefined, top: 15, recent: 100 } },
        }),
      ),
  });

  const mapQuery = useQuery({
    queryKey: ["retailers", "map", region, minRank1],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/retailers/map", {
          params: { query: { region: region || undefined, min_rank1: minRank1 } },
        }),
      ),
  });

  const detailQuery = useQuery({
    queryKey: ["retailers", "detail", selectedId],
    enabled: selectedId !== null,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/retailers/{retailer_id}", {
          params: { path: { retailer_id: selectedId ?? "" } },
        }),
      ),
  });

  if (summaryQuery.isLoading) {
    return <LoadingBlock label="전국 1·2등 당첨 판매점 통계를 불러오는 중..." />;
  }
  if (summaryQuery.isError) {
    return <ErrorBanner error={summaryQuery.error} onRetry={() => summaryQuery.refetch()} />;
  }

  const summary = summaryQuery.data;
  if (!summary) return null;

  const ranking = rankMode === "all" ? summary.top_offline_all : summary.top_offline_recent;
  const crowding = summary.prize_crowding;

  return (
    <div className="space-y-6">
      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="집계 1등 당첨 건수"
          value={`${formatNumber(summary.total_rank1_wins)}건`}
          sub={`제 ${summary.first_round}회 ~ 제 ${summary.last_round}회 · 2등 ${formatNumber(summary.total_rank2_wins)}건`}
          tone="sky"
        />
        <StatCard
          label="1등 자동 선택 비중"
          value={formatPct(summary.auto_rank1_share_pct)}
          sub={`온라인(동행복권) 1등 ${formatNumber(summary.online_rank1_wins)}건`}
        />
        <StatCard
          label="생일 편중 회차 1등 평균"
          value={crowding ? formatCompactKrw(crowding.birthday_heavy_mean_prize_krw) : "—"}
          sub={
            crowding
              ? `평균 ${crowding.birthday_heavy_mean_winners.toFixed(1)}명 분할 (${crowding.birthday_heavy_rounds}회)`
              : undefined
          }
          tone="rose"
        />
        <StatCard
          label="고번호(32~45) 회차 1등 평균"
          value={crowding ? formatCompactKrw(crowding.high_number_mean_prize_krw) : "—"}
          sub={
            crowding
              ? `평균 ${crowding.high_number_mean_winners.toFixed(1)}명 분할 (${crowding.high_number_rounds}회)`
              : undefined
          }
          tone="emerald"
        />
      </div>

      {/* 필터 + 지도 + 상세 패널 */}
      <SectionCard
        title="전국 오프라인 당첨 명당 지도"
        subtitle="마커 크기는 1등 당첨 횟수에 비례합니다. 마커나 랭킹 행을 클릭하면 판매점별 전체 당첨 이력을 확인할 수 있습니다."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="지역 선택"
              value={region}
              onChange={(e) => setRegion(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            >
              <option value="">전국 전체</option>
              {summary.regions.map((r) => (
                <option key={r.region} value={r.region}>
                  {r.region} (1등 {r.rank1_wins}건)
                </option>
              ))}
            </select>
            <select
              aria-label="최소 1등 당첨 횟수"
              value={minRank1}
              onChange={(e) => setMinRank1(Number(e.target.value))}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-xs text-white"
            >
              <option value={1}>1등 1회 이상</option>
              <option value={2}>1등 2회 이상</option>
              <option value={3}>1등 3회 이상</option>
              <option value={5}>1등 5회 이상</option>
              <option value={10}>1등 10회 이상</option>
            </select>
            <Badge tone="sky">표시 {formatNumber(mapQuery.data?.total ?? 0)}곳</Badge>
          </div>
        }
      >
        {mapQuery.isError && (
          <ErrorBanner error={mapQuery.error} onRetry={() => mapQuery.refetch()} />
        )}
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          <div className={selectedId ? "lg:col-span-2" : "lg:col-span-3"}>
            <RetailerLeafletMap
              points={mapQuery.data?.points ?? []}
              selectedId={selectedId}
              onSelect={setSelectedId}
            />
          </div>

          {selectedId && (
            <aside className="flex h-[440px] flex-col rounded-xl border border-slate-700/80 bg-slate-950/90 p-4">
              <div className="flex items-start justify-between gap-2 border-b border-slate-800 pb-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <Store className="h-4 w-4 shrink-0 text-sky-400" />
                    <h3 className="truncate text-sm font-bold text-white">
                      {detailQuery.data?.name ?? "판매점 상세"}
                    </h3>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">
                    {detailQuery.data?.road_address ?? detailQuery.data?.address ?? ""}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedId(null)}
                  aria-label="상세 패널 닫기"
                  className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              {detailQuery.isLoading && <LoadingBlock label="이력 조회 중..." />}
              {detailQuery.isError && <ErrorBanner error={detailQuery.error} />}

              {detailQuery.data && (
                <>
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <Badge tone="amber">1등 {detailQuery.data.rank1_wins}회</Badge>
                    <Badge tone="sky">2등 {detailQuery.data.rank2_wins}회</Badge>
                    <Badge tone={detailQuery.data.status === "정상" ? "emerald" : "slate"}>
                      {detailQuery.data.status}
                    </Badge>
                    {detailQuery.data.phone && (
                      <span className="inline-flex items-center gap-1 font-mono text-[11px] text-slate-400">
                        <Phone className="h-3 w-3" />
                        {detailQuery.data.phone}
                      </span>
                    )}
                  </div>

                  <div className="mt-3 flex-1 overflow-y-auto pr-1">
                    <table className="w-full text-left text-xs">
                      <thead className="sticky top-0 bg-slate-950 text-slate-400">
                        <tr className="border-b border-slate-800">
                          <th className="py-1.5 font-medium">회차</th>
                          <th className="py-1.5 font-medium">등수</th>
                          <th className="py-1.5 font-medium">유형</th>
                          <th className="py-1.5 text-right font-medium">건수</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/60">
                        {detailQuery.data.events.map((ev, idx) => (
                          <tr key={`${ev.round}-${ev.rank}-${ev.purchase_type}-${idx}`}>
                            <td className="py-1.5 font-mono text-slate-200">{ev.round}회</td>
                            <td className="py-1.5">
                              <Badge tone={ev.rank === 1 ? "amber" : "sky"}>{ev.rank}등</Badge>
                            </td>
                            <td className="py-1.5 text-slate-300">
                              {PURCHASE_TYPE_LABELS[ev.purchase_type] ?? ev.purchase_type}
                            </td>
                            <td className="py-1.5 text-right font-mono text-slate-200">
                              {ev.win_count}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </aside>
          )}
        </div>
      </SectionCard>

      {/* 오프라인 랭킹 & 동일 회차 다수 수동 당첨 알림 */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <SectionCard
          title="오프라인 배출 TOP 판매점"
          subtitle="판매량 비례 현상이므로 '명당'의 확률 우위가 아닌 누적 판매량 지표로 해석해야 합니다."
          className="lg:col-span-2"
          action={
            <div className="inline-flex rounded-lg border border-slate-800 bg-slate-950 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setRankMode("all")}
                className={clsx(
                  "rounded-md px-2.5 py-1 font-medium",
                  rankMode === "all" ? "bg-slate-800 text-white" : "text-slate-400",
                )}
              >
                역대 누적
              </button>
              <button
                type="button"
                onClick={() => setRankMode("recent")}
                className={clsx(
                  "rounded-md px-2.5 py-1 font-medium",
                  rankMode === "recent" ? "bg-slate-800 text-white" : "text-slate-400",
                )}
              >
                최근 {summary.recent_window}회
              </button>
            </div>
          }
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-3 font-medium">#</th>
                  <th className="py-2 pr-3 font-medium">판매점</th>
                  <th className="py-2 pr-3 font-medium">지역</th>
                  <th className="py-2 pr-3 text-right font-medium">1등 (자/수/반)</th>
                  <th className="py-2 pr-3 text-right font-medium">2등</th>
                  <th className="py-2 text-right font-medium">최근 당첨</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {ranking.map((shop, idx) => (
                  <tr
                    key={shop.retailer_id}
                    tabIndex={0}
                    onClick={() => setSelectedId(shop.retailer_id)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        setSelectedId(shop.retailer_id);
                      }
                    }}
                    className="cursor-pointer transition hover:bg-slate-800/40 focus:bg-slate-800/60 focus:outline-none"
                  >
                    <td className="py-2.5 pr-3 font-mono text-slate-500">{idx + 1}</td>
                    <td className="py-2.5 pr-3">
                      <div className="flex items-center gap-1.5 font-medium text-white">
                        <MapPin className="h-3.5 w-3.5 shrink-0 text-sky-400" />
                        <span>{shop.name}</span>
                      </div>
                      <p className="mt-0.5 truncate text-[11px] text-slate-500">{shop.address}</p>
                    </td>
                    <td className="py-2.5 pr-3 text-slate-300">
                      {shop.region} {shop.district ?? ""}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums">
                      <span className="font-bold text-amber-300">{shop.rank1_wins}</span>
                      <span className="ml-1 text-[11px] text-slate-500">
                        ({shop.auto_rank1}/{shop.manual_rank1}/{shop.semi_auto_rank1})
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono text-slate-300 tabular-nums">
                      {shop.rank2_wins}
                    </td>
                    <td className="py-2.5 text-right font-mono text-slate-400 tabular-nums">
                      {shop.last_win_round}회
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        <SectionCard
          title="동일 판매점 다수 수동 1등"
          subtitle="한 회차에서 동일 번호 수동 복수 구매로 추정되는 사례"
        >
          <div className="space-y-2.5">
            {summary.multi_manual_alerts.slice(0, 10).map((alert) => (
              <button
                key={`${alert.round}-${alert.retailer_id}`}
                type="button"
                onClick={() => setSelectedId(alert.retailer_id)}
                className="flex w-full items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2.5 text-left transition hover:border-amber-500/40"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <AlertCircle className="h-3.5 w-3.5 shrink-0 text-amber-400" />
                    <span className="truncate text-xs font-semibold text-white">{alert.name}</span>
                  </div>
                  <p className="mt-0.5 font-mono text-[11px] text-slate-400">
                    제 {alert.round}회 · {alert.region}
                  </p>
                </div>
                <Badge tone="amber">수동 {alert.win_count}게임</Badge>
              </button>
            ))}
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
