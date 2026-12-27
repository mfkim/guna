import type { components } from "@/api/schema";

export type RetailerMapPoint = components["schemas"]["RetailerMapPoint"];

export interface HubPreset {
  id: string;
  label: string;
  lat: number;
  lng: number;
}

export interface NearbyRetailer extends RetailerMapPoint {
  distanceKm: number;
}

export const KOREA_HUB_PRESETS: ReadonlyArray<HubPreset> = [
  { id: "seoul-station", label: "서울역", lat: 37.5547, lng: 126.9707 },
  { id: "gangnam", label: "강남역", lat: 37.4979, lng: 127.0276 },
  { id: "busan-seomyeon", label: "부산 서면", lat: 35.1578, lng: 129.0591 },
  { id: "daegu-dongseongro", label: "대구 동성로", lat: 35.8691, lng: 128.5944 },
  { id: "daejeon-station", label: "대전역", lat: 36.3325, lng: 127.4342 },
  { id: "gwangju-sangmu", label: "광주 상무", lat: 35.1531, lng: 126.8515 },
];

const EARTH_RADIUS_KM = 6371;

function toRadians(deg: number): number {
  return (deg * Math.PI) / 180;
}

export function haversineDistanceKm(
  lat1: number,
  lng1: number,
  lat2: number,
  lng2: number,
): number {
  const dLat = toRadians(lat2 - lat1);
  const dLng = toRadians(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(toRadians(lat1)) * Math.cos(toRadians(lat2)) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return EARTH_RADIUS_KM * c;
}

export function formatDistance(distanceKm: number): string {
  if (!Number.isFinite(distanceKm) || distanceKm < 0) return "—";
  if (distanceKm < 1) {
    return `${Math.round(distanceKm * 1000)}m`;
  }
  return `${distanceKm.toFixed(distanceKm < 10 ? 1 : 0)}km`;
}

export function findNearbyRetailers(
  points: ReadonlyArray<RetailerMapPoint>,
  origin: { lat: number; lng: number },
  options: { radiusKm: number | null; minRank1?: number; limit?: number } = { radiusKm: 5 },
): NearbyRetailer[] {
  const minRank1 = options.minRank1 ?? 0;
  const limit = options.limit ?? 50;

  const list: NearbyRetailer[] = [];
  for (const pt of points) {
    if (pt.rank1_wins < minRank1) continue;
    const distanceKm = haversineDistanceKm(origin.lat, origin.lng, pt.latitude, pt.longitude);
    if (options.radiusKm !== null && distanceKm > options.radiusKm) continue;
    list.push({ ...pt, distanceKm });
  }

  list.sort((a, b) => {
    if (Math.abs(a.distanceKm - b.distanceKm) > 0.01) {
      return a.distanceKm - b.distanceKm;
    }
    return b.rank1_wins - a.rank1_wins;
  });

  return list.slice(0, limit);
}

export function buildKakaoMapUrl(point: {
  name: string;
  latitude: number;
  longitude: number;
}): string {
  const encodedName = encodeURIComponent(point.name);
  return `https://map.kakao.com/link/map/${encodedName},${point.latitude},${point.longitude}`;
}

export function buildNaverMapUrl(point: { name: string; address?: string }): string {
  const query = encodeURIComponent(point.address ? `${point.name} ${point.address}` : point.name);
  return `https://map.naver.com/p/search/${query}`;
}
