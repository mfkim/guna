import type { components } from "@/api/schema";
import { formatCompactKrw } from "./format";

export type TimeMachineResult = components["schemas"]["TimeMachineResponse"];

export function buildTimeMachineShareText(data: TimeMachineResult): string {
  const roi = data.roi_pct > 0 ? `+${data.roi_pct.toFixed(1)}%` : `${data.roi_pct.toFixed(1)}%`;
  const nums = data.numbers.join(" · ");
  const lines = [
    `[구나 내 번호 타임머신] ${nums}`,
    data.share_headline,
    `• 기간: ${data.first_round}~${data.last_round}회 (${data.rounds_simulated}회)`,
    `• 총 구매액: ${formatCompactKrw(data.total_spent_krw)} / 세후 당첨: ${formatCompactKrw(data.total_net_prize_krw)} (${roi})`,
    `• 독식 지수: ${data.predicted_crowding_ratio.toFixed(2)}x (${data.crowding_label})`,
    `• 당첨 횟수: 1등 ${data.rank_counts["1"] ?? 0} · 2등 ${data.rank_counts["2"] ?? 0} · 3등 ${data.rank_counts["3"] ?? 0} · 4등 ${data.rank_counts["4"] ?? 0} · 5등 ${data.rank_counts["5"] ?? 0}`,
    "guna.kr · 내 손안의 로또 가계부",
  ];
  return lines.join("\n");
}

function getBallGradientColors(num: number): [string, string] {
  if (num <= 10) return ["#facc15", "#d97706"];
  if (num <= 20) return ["#38bdf8", "#0284c7"];
  if (num <= 30) return ["#fb7185", "#e11d48"];
  if (num <= 40) return ["#94a3b8", "#475569"];
  return ["#34d399", "#059669"];
}

function drawRoundedRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

function wrapText(
  ctx: CanvasRenderingContext2D,
  text: string,
  maxWidth: number,
  maxLines: number,
): string[] {
  const chars = Array.from(text);
  const lines: string[] = [];
  let current = "";
  for (const ch of chars) {
    const next = current + ch;
    if (ctx.measureText(next).width > maxWidth && current.length > 0) {
      lines.push(current.trimEnd());
      current = ch === " " ? "" : ch;
      if (lines.length === maxLines - 1) {
        break;
      }
    } else {
      current = next;
    }
  }
  const consumed = lines.join("").length;
  const rest = text.slice(consumed).trimStart();
  if (rest.length > 0) {
    let tail = rest;
    if (ctx.measureText(tail).width > maxWidth) {
      while (tail.length > 0 && ctx.measureText(`${tail}…`).width > maxWidth) {
        tail = tail.slice(0, -1);
      }
      tail = `${tail}…`;
    }
    lines.push(tail);
  }
  return lines.slice(0, maxLines);
}

const FONT_STACK =
  '"Pretendard Variable", Pretendard, -apple-system, BlinkMacSystemFont, system-ui, sans-serif';

export function renderTimeMachineCardToCanvas(
  canvas: HTMLCanvasElement,
  data: TimeMachineResult,
): boolean {
  const ctx = canvas.getContext("2d");
  if (!ctx) return false;

  const width = 1080;
  const height = 1350;
  canvas.width = width;
  canvas.height = height;

  // Royal-blue / indigo gradient background
  const bg = ctx.createLinearGradient(0, 0, width, height);
  bg.addColorStop(0, "#1d4ed8");
  bg.addColorStop(0.52, "#312e81");
  bg.addColorStop(1, "#0f172a");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, width, height);

  // Subtle decorative glow orbs
  const orb1 = ctx.createRadialGradient(920, 140, 20, 920, 140, 420);
  orb1.addColorStop(0, "rgba(96, 165, 250, 0.36)");
  orb1.addColorStop(1, "rgba(96, 165, 250, 0)");
  ctx.fillStyle = orb1;
  ctx.fillRect(0, 0, width, height);

  const orb2 = ctx.createRadialGradient(140, 1180, 20, 140, 1180, 460);
  orb2.addColorStop(0, "rgba(129, 140, 248, 0.28)");
  orb2.addColorStop(1, "rgba(129, 140, 248, 0)");
  ctx.fillStyle = orb2;
  ctx.fillRect(0, 0, width, height);

  // Outer glass card frame
  drawRoundedRect(ctx, 64, 68, width - 128, height - 136, 48);
  ctx.fillStyle = "rgba(255, 255, 255, 0.08)";
  ctx.fill();
  ctx.strokeStyle = "rgba(255, 255, 255, 0.2)";
  ctx.lineWidth = 2;
  ctx.stroke();

  // Header brand badge
  drawRoundedRect(ctx, 112, 126, 290, 52, 26);
  ctx.fillStyle = "rgba(255, 255, 255, 0.16)";
  ctx.fill();
  ctx.fillStyle = "#ffffff";
  ctx.font = `700 24px ${FONT_STACK}`;
  ctx.textBaseline = "middle";
  ctx.textAlign = "left";
  ctx.fillText("구나 · 내 번호 타임머신", 140, 152);

  // Range badge on right
  ctx.fillStyle = "rgba(226, 232, 240, 0.88)";
  ctx.font = `600 22px ${FONT_STACK}`;
  ctx.textAlign = "right";
  ctx.fillText(
    `${data.first_round}~${data.last_round}회 (${data.rounds_simulated}회)`,
    width - 112,
    152,
  );

  // Headline
  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.fillStyle = "#ffffff";
  ctx.font = `800 50px ${FONT_STACK}`;
  const headlineLines = wrapText(ctx, data.share_headline, width - 224, 3);
  let y = 228;
  for (const line of headlineLines) {
    ctx.fillText(line, 112, y);
    y += 68;
  }

  // Lotto Balls row
  const ballY = Math.max(430, y + 48);
  const ballRadius = 56;
  const ballGap = 24;
  const totalBallsWidth =
    data.numbers.length * (ballRadius * 2) + (data.numbers.length - 1) * ballGap;
  let ballX = (width - totalBallsWidth) / 2 + ballRadius;

  for (const num of data.numbers) {
    const [topColor, bottomColor] = getBallGradientColors(num);
    ctx.save();
    ctx.shadowColor = "rgba(0, 0, 0, 0.35)";
    ctx.shadowBlur = 22;
    ctx.shadowOffsetY = 10;

    const grad = ctx.createRadialGradient(ballX - 18, ballY - 20, 8, ballX, ballY, ballRadius);
    grad.addColorStop(0, topColor);
    grad.addColorStop(1, bottomColor);
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(ballX, ballY, ballRadius, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    // Inner specular highlight
    ctx.fillStyle = "rgba(255, 255, 255, 0.25)";
    ctx.beginPath();
    ctx.ellipse(ballX - 18, ballY - 22, 18, 10, -0.5, 0, Math.PI * 2);
    ctx.fill();

    // Number label
    ctx.fillStyle = "#ffffff";
    ctx.font = `800 44px ${FONT_STACK}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(num), ballX, ballY + 2);

    ballX += ballRadius * 2 + ballGap;
  }

  // KPI 2x2 Grid
  const gridTop = ballY + 110;
  const cellW = (width - 224 - 28) / 2;
  const cellH = 148;
  const roiStr = data.roi_pct > 0 ? `+${data.roi_pct.toFixed(1)}%` : `${data.roi_pct.toFixed(1)}%`;
  const kpis = [
    { label: "총 구매액", value: formatCompactKrw(data.total_spent_krw), color: "#f8fafc" },
    {
      label: "세후 총 당첨금",
      value: formatCompactKrw(data.total_net_prize_krw),
      color: "#6ee7b7",
    },
    { label: "수익률 (ROI)", value: roiStr, color: data.roi_pct >= 0 ? "#6ee7b7" : "#fca5a5" },
    {
      label: "독식 지수 (예상 배수)",
      value: `${data.predicted_crowding_ratio.toFixed(2)}x`,
      color: "#93c5fd",
    },
  ];

  kpis.forEach((kpi, idx) => {
    const col = idx % 2;
    const row = Math.floor(idx / 2);
    const x = 112 + col * (cellW + 28);
    const cy = gridTop + row * (cellH + 24);
    drawRoundedRect(ctx, x, cy, cellW, cellH, 28);
    ctx.fillStyle = "rgba(15, 23, 42, 0.42)";
    ctx.fill();
    ctx.strokeStyle = "rgba(255, 255, 255, 0.14)";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.textAlign = "left";
    ctx.textBaseline = "top";
    ctx.fillStyle = "rgba(226, 232, 240, 0.78)";
    ctx.font = `600 24px ${FONT_STACK}`;
    ctx.fillText(kpi.label, x + 32, cy + 28);

    ctx.fillStyle = kpi.color;
    ctx.font = `800 44px ${FONT_STACK}`;
    ctx.fillText(kpi.value, x + 32, cy + 72);
  });

  // Crowding Badge Strip
  const badgeY = gridTop + cellH * 2 + 56;
  drawRoundedRect(ctx, 112, badgeY, width - 224, 72, 22);
  ctx.fillStyle = "rgba(59, 130, 246, 0.25)";
  ctx.fill();
  ctx.strokeStyle = "rgba(147, 197, 253, 0.35)";
  ctx.lineWidth = 1.5;
  ctx.stroke();
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillStyle = "#dbeafe";
  ctx.font = `700 26px ${FONT_STACK}`;
  ctx.fillText(
    `안티크라우딩 진단: ${data.crowding_label} · 총 ${data.total_hits}회 당첨`,
    width / 2,
    badgeY + 36,
  );

  // Rank Breakdown 5 Columns
  const rankTop = badgeY + 104;
  const rankGap = 16;
  const rankW = (width - 224 - rankGap * 4) / 5;
  for (let rank = 1; rank <= 5; rank++) {
    const rx = 112 + (rank - 1) * (rankW + rankGap);
    drawRoundedRect(ctx, rx, rankTop, rankW, 118, 22);
    ctx.fillStyle = "rgba(255, 255, 255, 0.09)";
    ctx.fill();

    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillStyle = "rgba(226, 232, 240, 0.78)";
    ctx.font = `600 22px ${FONT_STACK}`;
    ctx.fillText(`${rank}등`, rx + rankW / 2, rankTop + 22);

    ctx.fillStyle = "#ffffff";
    ctx.font = `800 32px ${FONT_STACK}`;
    ctx.fillText(`${data.rank_counts[String(rank)] ?? 0}회`, rx + rankW / 2, rankTop + 60);
  }

  // Watermark Footer
  ctx.fillStyle = "rgba(255, 255, 255, 0.16)";
  ctx.fillRect(112, height - 180, width - 224, 1.5);

  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  ctx.fillStyle = "#ffffff";
  ctx.font = `800 30px ${FONT_STACK}`;
  ctx.fillText("guna.kr · 내 손안의 로또 가계부", 112, height - 128);

  ctx.textAlign = "right";
  ctx.fillStyle = "rgba(226, 232, 240, 0.78)";
  ctx.font = `500 22px ${FONT_STACK}`;
  ctx.fillText("당첨 확률은 모두 1/8,145,060 동일", width - 112, height - 128);

  return true;
}

export async function canvasToPngBlob(canvas: HTMLCanvasElement): Promise<Blob | null> {
  return new Promise((resolve) => {
    canvas.toBlob((blob) => resolve(blob), "image/png");
  });
}
