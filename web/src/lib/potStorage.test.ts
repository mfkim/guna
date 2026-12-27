import { beforeEach, describe, expect, it } from "vitest";
import {
  buildPotShareMessage,
  buildPotShareUrl,
  loadRecentPots,
  saveRecentPot,
} from "./potStorage";

describe("potStorage", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("saves, deduplicates, and caps recent pots at 10", () => {
    for (let i = 1; i <= 12; i++) {
      saveRecentPot({
        inviteCode: `CODE${String(i).padStart(4, "0")}`,
        title: `팟 ${i}`,
        round: 1250 + i,
      });
    }
    const items = loadRecentPots();
    expect(items).toHaveLength(10);
    expect(items[0]?.inviteCode).toBe("CODE0012");

    const updated = saveRecentPot({
      inviteCode: "code0005",
      title: "팟 5 수정",
      round: 1255,
    });
    expect(updated).toHaveLength(10);
    expect(updated[0]?.inviteCode).toBe("CODE0005");
    expect(updated[0]?.title).toBe("팟 5 수정");
  });

  it("builds share URL and message cleanly", () => {
    const url = buildPotShareUrl("ab12cd34", "https://guna.kr");
    expect(url).toBe("https://guna.kr/?pot=AB12CD34");

    const msg = buildPotShareMessage(
      { inviteCode: "AB12CD34", title: "신년 회식 팟", round: 1257, entryCount: 4 },
      url,
    );
    expect(msg).toContain("신년 회식 팟");
    expect(msg).toContain("제 1257회 · 현재 4게임 참여 중");
    expect(msg).toContain("AB12CD34");
    expect(msg).toContain(url);
  });
});
