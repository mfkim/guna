import { api, unwrap } from "@/api/client";
import { Badge, ErrorBanner, LoadingBlock } from "@/components/UiPrimitives";
import {
  KOREA_HUB_PRESETS,
  type NearbyRetailer,
  buildKakaoMapUrl,
  buildNaverMapUrl,
  findNearbyRetailers,
  formatDistance,
} from "@/lib/geo";
import { useTheme } from "@/lib/theme";
import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import L from "leaflet";
import { Crosshair, ExternalLink, MapPin, Navigation, Trophy } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

const RADIUS_OPTIONS: ReadonlyArray<{ label: string; value: number | null }> = [
  { label: "1km", value: 1 },
  { label: "3km", value: 3 },
  { label: "5km", value: 5 },
  { label: "10km", value: 10 },
  { label: "전체", value: null },
];

function NearbyLeafletMap({
  origin,
  radiusKm,
  retailers,
  selectedId,
  onSelect,
}: {
  origin: { lat: number; lng: number };
  radiusKm: number | null;
  retailers: NearbyRetailer[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const { resolved } = useTheme();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tileRef = useRef<L.TileLayer | null>(null);
  const overlayRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [origin.lat, origin.lng],
      zoom: 13,
      zoomControl: true,
    });
    overlayRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      tileRef.current = null;
      overlayRef.current = null;
    };
  }, [origin.lat, origin.lng]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (tileRef.current) {
      map.removeLayer(tileRef.current);
      tileRef.current = null;
    }
    const url =
      resolved === "dark"
        ? "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
        : "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png";
    tileRef.current = L.tileLayer(url, {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      maxZoom: 18,
    }).addTo(map);
  }, [resolved]);

  useEffect(() => {
    const map = mapRef.current;
    const group = overlayRef.current;
    if (!map || !group) return;

    group.clearLayers();

    if (radiusKm !== null) {
      L.circle([origin.lat, origin.lng], {
        radius: radiusKm * 1000,
        color: "#3182f6",
        weight: 1.5,
        dashArray: "6 6",
        fillColor: "#3182f6",
        fillOpacity: 0.08,
      }).addTo(group);
    }

    // Current origin marker
    L.circleMarker([origin.lat, origin.lng], {
      radius: 8,
      color: "#ffffff",
      weight: 3,
      fillColor: "#1d4ed8",
      fillOpacity: 1,
    })
      .bindTooltip("내 기준 위치", { direction: "top", offset: [0, -8] })
      .addTo(group);

    for (const store of retailers) {
      const isSelected = store.retailer_id === selectedId;
      const radius = Math.min(16, 6 + Math.sqrt(Math.max(1, store.rank1_wins)) * 2.2);
      const color = isSelected
        ? "#f59e0b"
        : store.rank1_wins >= 5
          ? "#e11d48"
          : store.rank1_wins >= 1
            ? "#2563eb"
            : "#10b981";

      const marker = L.circleMarker([store.latitude, store.longitude], {
        radius,
        color: isSelected ? "#111827" : "#ffffff",
        weight: isSelected ? 2.5 : 1.5,
        fillColor: color,
        fillOpacity: isSelected ? 0.96 : 0.82,
      });

      marker.bindTooltip(
        `<div style="font-size:12px"><strong>${store.name}</strong><br/>${formatDistance(store.distanceKm)} · 1등 ${store.rank1_wins}회 · 2등 ${store.rank2_wins}회</div>`,
        { direction: "top", offset: [0, -6] },
      );
      marker.on("click", () => onSelect(store.retailer_id));
      marker.addTo(group);
    }

    const zoomByRadius =
      radiusKm === null ? 7 : radiusKm <= 1 ? 14 : radiusKm <= 3 ? 13 : radiusKm <= 5 ? 12 : 11;
    map.setView([origin.lat, origin.lng], zoomByRadius, { animate: true });
  }, [origin.lat, origin.lng, radiusKm, retailers, selectedId, onSelect]);

  return (
    <div
      ref={containerRef}
      className="h-[300px] w-full overflow-hidden rounded-2xl border border-[var(--border-default)] bg-[var(--bg-subtle)] sm:h-[360px]"
    />
  );
}

export function NearbyRetailersPanel() {
  const defaultHub = KOREA_HUB_PRESETS[0] ?? {
    id: "seoul-station",
    label: "서울역",
    lat: 37.5547,
    lng: 126.9707,
  };
  const [origin, setOrigin] = useState<{ lat: number; lng: number; label: string }>({
    lat: defaultHub.lat,
    lng: defaultHub.lng,
    label: defaultHub.label,
  });
  const [radiusKm, setRadiusKm] = useState<number | null>(5);
  const [onlyRank1, setOnlyRank1] = useState(true);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [geoLoading, setGeoLoading] = useState(false);
  const [geoNotice, setGeoNotice] = useState<string | null>(null);

  const mapQuery = useQuery({
    queryKey: ["retailers", "map", "nearby-all"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/retailers/map", {
          params: { query: { min_rank1: 0, limit: 2000 } },
        }),
      ),
    staleTime: 5 * 60_000,
  });

  const nearbyList = useMemo(() => {
    const pts = mapQuery.data?.points ?? [];
    return findNearbyRetailers(pts, origin, {
      radiusKm,
      minRank1: onlyRank1 ? 1 : 0,
      limit: 60,
    });
  }, [mapQuery.data?.points, origin, radiusKm, onlyRank1]);

  function handleUseGps() {
    if (typeof navigator === "undefined" || !("geolocation" in navigator)) {
      setGeoNotice("이 브라우저에서는 위치 조회를 지원하지 않아요. 지역 버튼을 선택해 주세요.");
      return;
    }
    setGeoLoading(true);
    setGeoNotice(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setGeoLoading(false);
        setSelectedId(null);
        setOrigin({
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          label: "현재 GPS 위치",
        });
      },
      () => {
        setGeoLoading(false);
        setGeoNotice(
          "위치 권한을 허용하지 못했어요. 아래 주요 거점을 눌러 주변 명당을 확인해 보세요.",
        );
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 60_000 },
    );
  }

  return (
    <div className="space-y-4">
      <section className="guna-card space-y-4 p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-extrabold text-[var(--text-primary)]">
              내 주변 1등 명당 레이더
            </h2>
            <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
              현재 위치 또는 주요 거점 반경 내 당첨 판매점을 거리순으로 찾고 길찾기로 바로 연결해
              드려요.
            </p>
          </div>
          <button
            type="button"
            disabled={geoLoading}
            onClick={handleUseGps}
            className="guna-btn-primary h-9 px-3.5 text-xs"
          >
            <Crosshair className="h-3.5 w-3.5" aria-hidden="true" />
            {geoLoading ? "위치 찾는 중..." : "내 위치로 찾기"}
          </button>
        </div>

        {/* Hub presets */}
        <div className="flex flex-wrap gap-1.5">
          {KOREA_HUB_PRESETS.map((hub) => {
            const active = origin.label === hub.label;
            return (
              <button
                key={hub.id}
                type="button"
                onClick={() => {
                  setGeoNotice(null);
                  setSelectedId(null);
                  setOrigin({ lat: hub.lat, lng: hub.lng, label: hub.label });
                }}
                className={clsx(
                  "rounded-full border px-3 py-1 text-xs font-semibold transition-colors",
                  active
                    ? "border-[var(--brand)] bg-[var(--brand-soft)] text-[var(--brand)]"
                    : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
                )}
              >
                {hub.label}
              </button>
            );
          })}
        </div>

        {/* Radius & filter bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-default)] pt-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {RADIUS_OPTIONS.map((opt) => {
              const active = radiusKm === opt.value;
              return (
                <button
                  key={opt.label}
                  type="button"
                  onClick={() => setRadiusKm(opt.value)}
                  className={clsx(
                    "rounded-xl px-2.5 py-1 text-xs font-bold transition-colors",
                    active
                      ? "bg-[var(--brand)] text-white"
                      : "bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
                  )}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>

          <button
            type="button"
            onClick={() => setOnlyRank1((v) => !v)}
            aria-pressed={onlyRank1}
            className={clsx(
              "inline-flex items-center gap-1.5 rounded-xl border px-3 py-1 text-xs font-bold transition-colors",
              onlyRank1
                ? "border-amber-500/35 bg-[var(--warning-soft)] text-amber-700 dark:text-amber-200"
                : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
            )}
          >
            <Trophy className="h-3.5 w-3.5" aria-hidden="true" />
            {onlyRank1 ? "1등 배출점만" : "1·2등 전체"}
          </button>
        </div>

        {geoNotice && (
          <p className="rounded-xl bg-[var(--warning-soft)] px-3 py-2 text-xs font-medium text-amber-800 dark:text-amber-200">
            {geoNotice}
          </p>
        )}

        {mapQuery.isLoading ? (
          <LoadingBlock label="전국 명당 좌표를 불러오는 중..." />
        ) : mapQuery.isError ? (
          <ErrorBanner error={mapQuery.error} onRetry={() => mapQuery.refetch()} />
        ) : (
          <NearbyLeafletMap
            origin={origin}
            radiusKm={radiusKm}
            retailers={nearbyList}
            selectedId={selectedId}
            onSelect={setSelectedId}
          />
        )}
      </section>

      {/* Results List */}
      {!mapQuery.isLoading && !mapQuery.isError && (
        <section className="guna-card space-y-3 p-4 sm:p-5">
          <div className="flex items-center justify-between gap-2">
            <h3 className="flex items-center gap-1.5 text-sm font-extrabold text-[var(--text-primary)]">
              <Navigation className="h-4 w-4 text-[var(--brand)]" aria-hidden="true" />
              {origin.label} 기준{" "}
              <span className="text-[var(--brand)] tabular-nums">{nearbyList.length}곳</span>
            </h3>
            <Badge tone="slate">
              {radiusKm !== null ? `반경 ${radiusKm}km` : "거리 제한 없음"}
            </Badge>
          </div>

          {nearbyList.length === 0 ? (
            <div className="guna-subtle p-6 text-center text-xs text-[var(--text-secondary)]">
              선택한 반경 내 조건에 맞는 당첨 판매점이 없어요. 반경을 넓히거나 1·2등 전체 보기를
              눌러보세요.
            </div>
          ) : (
            <div className="space-y-2.5">
              {nearbyList.map((store) => {
                const selected = store.retailer_id === selectedId;
                return (
                  <article
                    key={store.retailer_id}
                    className={clsx(
                      "rounded-2xl border p-3.5 transition-colors",
                      selected
                        ? "border-[var(--brand)] bg-[var(--brand-soft)]"
                        : "border-[var(--border-default)] bg-[var(--bg-subtle)]",
                    )}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => setSelectedId(store.retailer_id)}
                        className="min-w-0 flex-1 text-left"
                      >
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-sm font-extrabold text-[var(--text-primary)]">
                            {store.name}
                          </span>
                          <Badge
                            tone={
                              store.rank1_wins >= 5
                                ? "rose"
                                : store.rank1_wins >= 1
                                  ? "sky"
                                  : "emerald"
                            }
                          >
                            1등 {store.rank1_wins}회
                          </Badge>
                          <Badge tone="slate">2등 {store.rank2_wins}회</Badge>
                        </div>
                        <p className="mt-1 flex items-center gap-1 text-xs text-[var(--text-secondary)]">
                          <MapPin className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          <span className="truncate">{store.address}</span>
                        </p>
                      </button>

                      <span className="shrink-0 font-mono text-sm font-extrabold text-[var(--brand)] tabular-nums">
                        {formatDistance(store.distanceKm)}
                      </span>
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center gap-2 border-t border-[var(--border-default)] pt-2.5">
                      <a
                        href={buildKakaoMapUrl(store)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex h-8 items-center gap-1 rounded-xl bg-[#fee500] px-3 text-[11px] font-bold text-[#191919] hover:brightness-95"
                      >
                        카카오맵
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                      <a
                        href={buildNaverMapUrl(store)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex h-8 items-center gap-1 rounded-xl bg-[#03c75a] px-3 text-[11px] font-bold text-white hover:brightness-95"
                      >
                        네이버지도
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                      <span className="ml-auto text-[11px] text-[var(--text-muted)] tabular-nums">
                        최근 당첨 제 {store.last_win_round}회
                      </span>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
