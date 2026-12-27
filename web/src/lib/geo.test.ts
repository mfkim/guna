import { describe, expect, it } from "vitest";
import {
  type RetailerMapPoint,
  buildKakaoMapUrl,
  buildNaverMapUrl,
  findNearbyRetailers,
  formatDistance,
  haversineDistanceKm,
} from "./geo";
import { type TimeMachineResult, buildTimeMachineShareText } from "./shareCard";

const SAMPLE_POINTS: RetailerMapPoint[] = [
  {
    retailer_id: "r1",
    name: "서울역 복권명당",
    address: "서울 용산구 한강대로 405",
    region: "서울",
    district: "용산구",
    latitude: 37.555,
    longitude: 126.971,
    rank1_wins: 8,
    rank2_wins: 24,
    last_win_round: 1255,
    status: "active",
  },
  {
    retailer_id: "r2",
    name: "시청 근처 로또방",
    address: "서울 중구 세종대로 110",
    region: "서울",
    district: "중구",
    latitude: 37.5665,
    longitude: 126.978,
    rank1_wins: 0,
    rank2_wins: 5,
    last_win_round: 1240,
    status: "active",
  },
  {
    retailer_id: "r3",
    name: "강남 1등 배출점",
    address: "서울 강남구 강남대로 396",
    region: "서울",
    district: "강남구",
    latitude: 37.4979,
    longitude: 127.0276,
    rank1_wins: 12,
    rank2_wins: 30,
    last_win_round: 1256,
    status: "active",
  },
  {
    retailer_id: "r4",
    name: "부산 서면 명당",
    address: "부산 부산진구 중앙대로 730",
    region: "부산",
    district: "부산진구",
    latitude: 35.1578,
    longitude: 129.0591,
    rank1_wins: 15,
    rank2_wins: 40,
    last_win_round: 1252,
    status: "active",
  },
];

describe("geo utilities", () => {
  it("computes realistic haversine distances", () => {
    const seoulToBusan = haversineDistanceKm(37.5547, 126.9707, 35.1578, 129.0591);
    expect(seoulToBusan).toBeGreaterThan(320);
    expect(seoulToBusan).toBeLessThan(335);
    expect(haversineDistanceKm(37.5, 127.0, 37.5, 127.0)).toBe(0);
  });

  it("formats meters and kilometers cleanly", () => {
    expect(formatDistance(0.05)).toBe("50m");
    expect(formatDistance(0.999)).toBe("999m");
    expect(formatDistance(1.24)).toBe("1.2km");
    expect(formatDistance(14.8)).toBe("15km");
    expect(formatDistance(-1)).toBe("—");
  });

  it("filters by radius and minRank1 and sorts by distance", () => {
    const seoulStation = { lat: 37.5547, lng: 126.9707 };

    const within5kmAll = findNearbyRetailers(SAMPLE_POINTS, seoulStation, {
      radiusKm: 5,
      minRank1: 0,
    });
    expect(within5kmAll.map((s) => s.retailer_id)).toEqual(["r1", "r2"]);

    const within5kmRank1Only = findNearbyRetailers(SAMPLE_POINTS, seoulStation, {
      radiusKm: 5,
      minRank1: 1,
    });
    expect(within5kmRank1Only.map((s) => s.retailer_id)).toEqual(["r1"]);

    const nationwideRank1 = findNearbyRetailers(SAMPLE_POINTS, seoulStation, {
      radiusKm: null,
      minRank1: 1,
    });
    expect(nationwideRank1.map((s) => s.retailer_id)).toEqual(["r1", "r3", "r4"]);
  });

  it("builds Kakao and Naver map deep links", () => {
    const point = {
      name: "서울역 복권명당",
      address: "서울 용산구 한강대로 405",
      latitude: 37.555,
      longitude: 126.971,
    };
    const kakao = buildKakaoMapUrl(point);
    const naver = buildNaverMapUrl(point);
    expect(kakao).toContain("https://map.kakao.com/link/map/");
    expect(kakao).toContain("37.555,126.971");
    expect(naver).toContain("https://map.naver.com/p/search/");
    expect(naver).toContain(encodeURIComponent(point.name));
  });
});

describe("buildTimeMachineShareText", () => {
  it("formats share text with watermark and rank counts", () => {
    const sample: TimeMachineResult = {
      numbers: [3, 12, 19, 27, 34, 42],
      first_round: 1,
      last_round: 1256,
      rounds_simulated: 1256,
      total_spent_krw: 1_256_000,
      total_gross_prize_krw: 250_000,
      total_net_prize_krw: 250_000,
      net_profit_krw: -1_006_000,
      roi_pct: -80.1,
      total_hits: 14,
      best_rank: 4,
      rank_counts: { "1": 0, "2": 0, "3": 0, "4": 3, "5": 11 },
      top_hits: [],
      predicted_crowding_ratio: 0.84,
      crowding_label: "독식 유리",
      crowding_reasons: [],
      share_headline: "꾸준히 샀다면 4등 3번, 5등 11번 됐구나!",
      used_estimated_prizes: false,
    };

    const text = buildTimeMachineShareText(sample);
    expect(text).toContain("3 · 12 · 19 · 27 · 34 · 42");
    expect(text).toContain("1~1256회 (1256회)");
    expect(text).toContain("4등 3 · 5등 11");
    expect(text).toContain("0.84x (독식 유리)");
    expect(text).toContain("guna.kr");
  });
});
