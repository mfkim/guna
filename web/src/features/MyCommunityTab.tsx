import { ApiProblemError, api, unwrap } from "@/api/client";
import { BadgeAvatar, BadgeProgressCard, CompactBadgeTags } from "@/components/BadgeAvatar";
import { LottoBall } from "@/components/LottoBall";
import { OmrSlipView } from "@/components/OmrSlipView";
import { Badge, ErrorBanner, LoadingBlock } from "@/components/UiPrimitives";
import { useAuth } from "@/lib/auth";
import { formatKrw } from "@/lib/format";
import type { LocalLedgerSummary } from "@/lib/localLedger";
import { type ThemeMode, useTheme } from "@/lib/theme";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import {
  Check,
  Copy,
  Dices,
  Flame,
  Heart,
  LayoutGrid,
  LogIn,
  LogOut,
  MessageSquare,
  Monitor,
  Moon,
  PenLine,
  Plus,
  QrCode,
  Send,
  Sun,
  Trash2,
  User,
  Users,
  Users2,
  X,
} from "lucide-react";
import { type FormEvent, Suspense, lazy, useState } from "react";

const BattlePanel = lazy(() => import("./BattlePanel").then((m) => ({ default: m.BattlePanel })));
const PotPanel = lazy(() => import("./PotPanel").then((m) => ({ default: m.PotPanel })));

type SubTab = "profile" | "feed" | "battle" | "pot";
type CategoryFilter = "all" | "win_cert" | "number_share" | "free";
type ComposerCategory = "free" | "number_share" | "win_cert";

const CATEGORY_LABEL: Record<string, string> = {
  win_cert: "당첨 인증",
  number_share: "번호 공유",
  free: "자유",
};

function randomSixSorted(): number[] {
  const pool = Array.from({ length: 45 }, (_, i) => i + 1);
  for (let i = pool.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    const tmp = pool[i] ?? 1;
    pool[i] = pool[j] ?? 1;
    pool[j] = tmp;
  }
  return pool.slice(0, 6).sort((a, b) => a - b);
}

export function MyCommunityTab({
  localSummary,
  latestRound,
  initialSub = "feed",
  initialPotCode = null,
  initialOpenPostId = null,
  initialFeedSort = "popular",
  initialFeedCategory = "all",
  onGoToLedger,
  onGoToQrScan,
}: {
  localSummary: LocalLedgerSummary;
  latestRound: number | null;
  initialSub?: SubTab;
  initialPotCode?: string | null;
  initialOpenPostId?: number | null;
  initialFeedSort?: "popular" | "latest";
  initialFeedCategory?: CategoryFilter;
  onGoToLedger: () => void;
  onGoToQrScan: () => void;
}) {
  const [sub, setSub] = useState<SubTab>(initialSub);
  const [selectedUserId, setSelectedUserId] = useState<number | null>(null);

  const miniProfileQuery = useQuery({
    queryKey: ["users", "public", selectedUserId],
    enabled: selectedUserId !== null,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/users/{user_id}/profile", {
          params: { path: { user_id: selectedUserId ?? 0 } },
        }),
      ),
  });

  return (
    <div className="space-y-4">
      <div className="guna-card grid grid-cols-4 gap-1 p-1.5">
        {(
          [
            { id: "feed", label: "피드", icon: Users },
            { id: "battle", label: "예측 배틀", icon: Flame },
            { id: "pot", label: "로또 팟", icon: Users2 },
            { id: "profile", label: "MY", icon: User },
          ] as const
        ).map((item) => {
          const Icon = item.icon;
          const active = sub === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setSub(item.id)}
              className={clsx(
                "flex h-10 flex-col items-center justify-center gap-0.5 rounded-xl px-1 text-[10px] font-bold transition-colors sm:flex-row sm:gap-1.5 sm:text-xs",
                active
                  ? "bg-[var(--brand)] text-white shadow-xs"
                  : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]",
              )}
            >
              <Icon className="h-3.5 w-3.5 sm:h-4 sm:w-4" aria-hidden="true" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </div>

      {sub === "feed" && (
        <CommunityFeedPanel
          initialOpenPostId={initialOpenPostId}
          initialSort={initialFeedSort}
          initialCategory={initialFeedCategory}
          onSelectUser={setSelectedUserId}
          onGoToQrScan={onGoToQrScan}
        />
      )}
      {sub === "profile" && (
        <ProfilePanel localSummary={localSummary} onGoToLedger={onGoToLedger} />
      )}
      {sub === "battle" && (
        <Suspense fallback={<LoadingBlock label="주간 예측 배틀을 불러오는 중..." />}>
          <BattlePanel onSelectUser={setSelectedUserId} />
        </Suspense>
      )}
      {sub === "pot" && (
        <Suspense fallback={<LoadingBlock label="단톡방 로또 팟을 불러오는 중..." />}>
          <PotPanel initialPotCode={initialPotCode} latestRound={latestRound} />
        </Suspense>
      )}

      {/* Shared Public mini-profile modal */}
      {selectedUserId !== null && (
        <dialog
          open
          aria-label="미니 프로필"
          className="fixed inset-0 z-50 m-0 flex h-full w-full max-w-none items-end justify-center border-0 bg-black/50 p-0 sm:items-center sm:p-4"
        >
          <div className="guna-card w-full max-w-sm space-y-4 rounded-b-none rounded-t-3xl p-5 sm:rounded-3xl">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-[var(--text-primary)]">미니 프로필</h3>
              <button
                type="button"
                aria-label="닫기"
                onClick={() => setSelectedUserId(null)}
                className="rounded-xl p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            {miniProfileQuery.data ? (
              <div className="space-y-4">
                <div className="flex items-center gap-3">
                  <BadgeAvatar
                    nickname={miniProfileQuery.data.nickname}
                    avatarUrl={miniProfileQuery.data.avatar_url}
                    frameCode={miniProfileQuery.data.badge.frame_code}
                    size="lg"
                  />
                  <div>
                    <p className="text-base font-extrabold text-[var(--text-primary)]">
                      {miniProfileQuery.data.nickname}
                    </p>
                    <CompactBadgeTags
                      compactRankTag={miniProfileQuery.data.badge.compact_rank_tag}
                      compactTotalTag={miniProfileQuery.data.badge.compact_total_tag}
                      bestRank={miniProfileQuery.data.badge.best_rank}
                    />
                  </div>
                </div>
                <BadgeProgressCard badge={miniProfileQuery.data.badge} />
              </div>
            ) : (
              <div className="py-8 text-center text-xs text-[var(--text-muted)]">
                불러오는 중...
              </div>
            )}
          </div>
        </dialog>
      )}
    </div>
  );
}

function ProfilePanel({
  localSummary,
  onGoToLedger,
}: {
  localSummary: LocalLedgerSummary;
  onGoToLedger: () => void;
}) {
  const { user, logout, openAuthModal, setUser } = useAuth();
  const { mode, setMode } = useTheme();
  const [editingNick, setEditingNick] = useState(false);
  const [nickInput, setNickInput] = useState(user?.nickname ?? "");
  const [nickError, setNickError] = useState<string | null>(null);

  const updateNickMutation = useMutation({
    mutationFn: async (nickname: string) =>
      unwrap(await api.PATCH("/api/v1/users/me", { body: { nickname } })),
    onSuccess: (updated) => {
      setUser(updated);
      setEditingNick(false);
      setNickError(null);
    },
    onError: (err) => {
      setNickError(err instanceof ApiProblemError ? err.detail : "닉네임 변경에 실패했습니다.");
    },
  });

  return (
    <div className="space-y-4">
      {user ? (
        <>
          <section className="guna-card space-y-4 p-4 sm:p-5">
            <div className="flex items-center justify-between gap-3">
              <div className="flex min-w-0 items-center gap-3.5">
                <BadgeAvatar
                  nickname={user.nickname}
                  avatarUrl={user.avatar_url}
                  frameCode={user.badge.frame_code}
                  size="lg"
                />
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <h2 className="truncate text-lg font-extrabold text-[var(--text-primary)]">
                      {user.nickname}
                    </h2>
                    <CompactBadgeTags
                      compactRankTag={user.badge.compact_rank_tag}
                      compactTotalTag={user.badge.compact_total_tag}
                      bestRank={user.badge.best_rank}
                    />
                  </div>
                  {user.email && (
                    <p className="mt-0.5 truncate text-xs text-[var(--text-secondary)]">
                      {user.email}
                    </p>
                  )}
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {user.has_password && <Badge tone="slate">이메일</Badge>}
                    {user.linked_providers.map((p) => (
                      <Badge key={p} tone={p === "kakao" ? "amber" : "sky"}>
                        {p === "kakao" ? "카카오" : "Google"}
                      </Badge>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            {editingNick ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  updateNickMutation.mutate(nickInput.trim());
                }}
                className="flex flex-wrap gap-2"
              >
                <input
                  type="text"
                  minLength={2}
                  maxLength={20}
                  value={nickInput}
                  onChange={(e) => setNickInput(e.target.value)}
                  className="guna-input flex-1 text-xs"
                />
                <button
                  type="submit"
                  disabled={updateNickMutation.isPending}
                  className="guna-btn-primary h-10 px-4 text-xs"
                >
                  저장
                </button>
                <button
                  type="button"
                  onClick={() => setEditingNick(false)}
                  className="guna-btn-secondary h-10 px-3 text-xs"
                >
                  취소
                </button>
                {nickError && <p className="w-full text-xs text-rose-500">{nickError}</p>}
              </form>
            ) : (
              <div className="flex flex-wrap gap-2 border-t border-[var(--border-default)] pt-3">
                <button
                  type="button"
                  onClick={() => {
                    setNickInput(user.nickname);
                    setEditingNick(true);
                  }}
                  className="guna-btn-secondary h-9 px-3.5 text-xs"
                >
                  <PenLine className="h-3.5 w-3.5" aria-hidden="true" />
                  닉네임 변경
                </button>
                <button
                  type="button"
                  onClick={() => logout()}
                  className="guna-btn-secondary ml-auto h-9 px-3.5 text-xs text-rose-600 dark:text-rose-300"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  로그아웃
                </button>
              </div>
            )}
          </section>

          <BadgeProgressCard badge={user.badge} />

          {localSummary.total_tickets > 0 && (
            <button
              type="button"
              onClick={onGoToLedger}
              className="guna-card flex w-full items-center justify-between gap-2 border-emerald-500/30 bg-[var(--success-soft)] p-4 text-left text-xs font-bold text-emerald-700 dark:text-emerald-200"
            >
              <span>
                로컬 기록 {localSummary.total_tickets}건이 남아 있어요. 가계부에서 동기화하기
              </span>
              <span>→</span>
            </button>
          )}
        </>
      ) : (
        <section className="guna-card space-y-4 p-5 text-center">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-[var(--brand-soft)] text-[var(--brand)]">
            <User className="h-8 w-8" aria-hidden="true" />
          </div>
          <div>
            <h2 className="text-lg font-extrabold text-[var(--text-primary)]">
              로그인 없이도 충분히 쓸 수 있어요
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
              다만 1초 로그인을 하면 기기 간 가계부 백업, 등수별 아바타 테두리, 당첨 인증 배지
              적립이 열려요.
            </p>
          </div>
          {localSummary.total_tickets > 0 && (
            <div className="guna-subtle p-3 text-xs font-semibold text-[var(--text-primary)]">
              현재 이 기기 저장 기록: {localSummary.total_tickets}건 · QR 당첨{" "}
              {localSummary.qr_verified_wins}회
            </div>
          )}
          <button
            type="button"
            onClick={() => openAuthModal("클라우드 백업과 당첨 인증 배지/칭호를 시작해 보세요.")}
            className="guna-btn-primary h-11 w-full text-sm"
          >
            <LogIn className="h-4 w-4" aria-hidden="true" />
            로그인 / 회원가입
          </button>
        </section>
      )}

      {/* Theme selector */}
      <section className="guna-card space-y-3 p-4 sm:p-5">
        <div>
          <h3 className="text-sm font-bold text-[var(--text-primary)]">화면 테마</h3>
          <p className="text-xs text-[var(--text-muted)]">밝은 라이트 모드 기본 · 다크 모드 전환</p>
        </div>
        <div className="grid grid-cols-3 gap-2">
          {(
            [
              { id: "light", label: "라이트", icon: Sun },
              { id: "dark", label: "다크", icon: Moon },
              { id: "system", label: "시스템", icon: Monitor },
            ] as ReadonlyArray<{ id: ThemeMode; label: string; icon: typeof Sun }>
          ).map((opt) => {
            const Icon = opt.icon;
            const active = mode === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => setMode(opt.id)}
                className={clsx(
                  "flex h-11 items-center justify-center gap-1.5 rounded-xl border text-xs font-bold transition-colors",
                  active
                    ? "border-[var(--brand)] bg-[var(--brand-soft)] text-[var(--brand)]"
                    : "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
                )}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {opt.label}
              </button>
            );
          })}
        </div>
      </section>
    </div>
  );
}

function PostCommentsSection({
  postId,
  onSelectUser,
}: {
  postId: number;
  onSelectUser: (userId: number) => void;
}) {
  const { user, openAuthModal } = useAuth();
  const qc = useQueryClient();
  const [commentText, setCommentText] = useState("");
  const [commentErr, setCommentErr] = useState<string | null>(null);

  const detailQuery = useQuery({
    queryKey: ["community", "post", postId],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/community/posts/{post_id}", {
          params: { path: { post_id: postId } },
        }),
      ),
  });

  const addCommentMutation = useMutation({
    mutationFn: async (content: string) =>
      unwrap(
        await api.POST("/api/v1/community/posts/{post_id}/comments", {
          params: { path: { post_id: postId } },
          body: { content },
        }),
      ),
    onSuccess: async () => {
      setCommentText("");
      setCommentErr(null);
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["community", "post", postId] }),
        qc.invalidateQueries({ queryKey: ["community", "posts"] }),
      ]);
    },
    onError: (err) => {
      setCommentErr(err instanceof ApiProblemError ? err.detail : "댓글 작성에 실패했습니다.");
    },
  });

  const deleteCommentMutation = useMutation({
    mutationFn: async (commentId: number) =>
      api.DELETE("/api/v1/community/posts/{post_id}/comments/{comment_id}", {
        params: { path: { post_id: postId, comment_id: commentId } },
      }),
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["community", "post", postId] }),
        qc.invalidateQueries({ queryKey: ["community", "posts"] }),
      ]);
    },
  });

  const comments = detailQuery.data?.comments ?? [];

  return (
    <div className="space-y-2.5 border-t border-[var(--border-default)] pt-3">
      {detailQuery.isLoading ? (
        <p className="text-[11px] text-[var(--text-muted)]">댓글을 불러오는 중...</p>
      ) : comments.length === 0 ? (
        <p className="text-[11px] text-[var(--text-muted)]">첫 댓글로 응원 메시지를 남겨보세요!</p>
      ) : (
        <div className="space-y-2">
          {comments.map((c) => (
            <div key={c.id} className="guna-subtle flex items-start justify-between gap-2 p-2.5">
              <div className="min-w-0 flex-1 space-y-1">
                <button
                  type="button"
                  onClick={() => onSelectUser(c.author.user_id)}
                  className="flex flex-wrap items-center gap-1.5 text-left"
                >
                  <BadgeAvatar
                    nickname={c.author.nickname}
                    avatarUrl={c.author.avatar_url}
                    frameCode={c.author.frame_code}
                    size="sm"
                  />
                  <span className="text-[11px] font-bold text-[var(--text-primary)]">
                    {c.author.nickname}
                  </span>
                  <CompactBadgeTags
                    compactRankTag={c.author.compact_rank_tag}
                    compactTotalTag={c.author.compact_total_tag}
                    bestRank={c.author.best_rank}
                  />
                </button>
                <p className="whitespace-pre-wrap pl-8 text-xs text-[var(--text-secondary)]">
                  {c.content}
                </p>
              </div>
              {user?.id === c.author.user_id && (
                <button
                  type="button"
                  aria-label="댓글 삭제"
                  disabled={deleteCommentMutation.isPending}
                  onClick={() => deleteCommentMutation.mutate(c.id)}
                  className="shrink-0 rounded-lg p-1 text-[var(--text-muted)] hover:bg-[var(--danger-soft)] hover:text-rose-500"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!user) {
            openAuthModal("댓글을 작성하려면 로그인해 주세요.");
            return;
          }
          const cleaned = commentText.trim();
          if (!cleaned) return;
          addCommentMutation.mutate(cleaned);
        }}
        className="flex gap-1.5"
      >
        <input
          type="text"
          maxLength={1000}
          value={commentText}
          onChange={(e) => setCommentText(e.target.value)}
          placeholder="따뜻한 축하·응원 댓글을 남겨보세요"
          className="guna-input flex-1 py-2 text-xs"
        />
        <button
          type="submit"
          disabled={addCommentMutation.isPending || !commentText.trim()}
          className="guna-btn-primary h-9 shrink-0 px-3 text-xs"
          aria-label="댓글 등록"
        >
          <Send className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </form>
      {commentErr && <p className="text-[11px] text-rose-500">{commentErr}</p>}
    </div>
  );
}

function CommunityFeedPanel({
  initialOpenPostId = null,
  initialSort = "popular",
  initialCategory = "all",
  onSelectUser,
  onGoToQrScan,
}: {
  initialOpenPostId?: number | null;
  initialSort?: "popular" | "latest";
  initialCategory?: CategoryFilter;
  onSelectUser: (userId: number) => void;
  onGoToQrScan: () => void;
}) {
  const { user, openAuthModal } = useAuth();
  const qc = useQueryClient();
  const [category, setCategory] = useState<CategoryFilter>(initialCategory);
  const [sortOrder, setSortOrder] = useState<"popular" | "latest">(initialSort);
  const [composerOpen, setComposerOpen] = useState(false);
  const [openCommentsPostId, setOpenCommentsPostId] = useState<number | null>(initialOpenPostId);
  const [omrGames, setOmrGames] = useState<number[][] | null>(null);
  const [copiedPostId, setCopiedPostId] = useState<number | null>(null);

  const [postCategory, setPostCategory] = useState<ComposerCategory>("free");
  const [postTitle, setPostTitle] = useState("");
  const [postContent, setPostContent] = useState("");
  const [sharedGames, setSharedGames] = useState<number[][]>([randomSixSorted()]);
  const [activeShareGame, setActiveShareGame] = useState(0);
  const [selectedTicketId, setSelectedTicketId] = useState<number | null>(null);
  const [postError, setPostError] = useState<string | null>(null);

  const feedQuery = useQuery({
    queryKey: ["community", "posts", category, sortOrder, user?.id],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/community/posts", {
          params: {
            query: {
              category: category === "all" ? undefined : category,
              sort: sortOrder,
              limit: 30,
            },
          },
        }),
      ),
  });

  async function handleCopySharedNumbers(postId: number, games: number[][]) {
    const text = games
      .map((nums, idx) => `${String.fromCharCode(65 + idx)}: ${nums.join(", ")}`)
      .join("\n");
    try {
      await navigator.clipboard?.writeText(text);
      setCopiedPostId(postId);
      window.setTimeout(() => setCopiedPostId((prev) => (prev === postId ? null : prev)), 1800);
    } catch {
      setCopiedPostId(null);
    }
  }

  const wonTicketsQuery = useQuery({
    queryKey: ["ledger", "tickets", "won-for-cert", user?.id],
    enabled: user !== null && composerOpen && postCategory === "win_cert",
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/ledger/tickets", {
          params: { query: { status: "won", limit: 50 } },
        }),
      ),
  });

  const verifiedWinTickets = (wonTicketsQuery.data?.items ?? []).filter((t) => t.is_qr_verified);

  const likeMutation = useMutation({
    mutationFn: async (postId: number) =>
      unwrap(
        await api.POST("/api/v1/community/posts/{post_id}/like", {
          params: { path: { post_id: postId } },
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["community", "posts"] }),
  });

  const deletePostMutation = useMutation({
    mutationFn: async (postId: number) =>
      api.DELETE("/api/v1/community/posts/{post_id}", {
        params: { path: { post_id: postId } },
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["community", "posts"] });
    },
  });

  const createPostMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/community/posts", {
          body: {
            category: postCategory,
            title: postTitle.trim(),
            content: postContent.trim(),
            shared_numbers: postCategory === "number_share" ? sharedGames : undefined,
            ticket_ledger_id:
              postCategory === "win_cert" ? (selectedTicketId ?? undefined) : undefined,
          },
        }),
      ),
    onSuccess: () => {
      setComposerOpen(false);
      setPostTitle("");
      setPostContent("");
      setSelectedTicketId(null);
      setSharedGames([randomSixSorted()]);
      setActiveShareGame(0);
      setPostError(null);
      qc.invalidateQueries({ queryKey: ["community", "posts"] });
    },
    onError: (err) => {
      setPostError(err instanceof ApiProblemError ? err.detail : "게시글 작성에 실패했습니다.");
    },
  });

  function toggleShareNumber(num: number) {
    setSharedGames((prev) =>
      prev.map((game, idx) => {
        if (idx !== activeShareGame) return game;
        if (game.includes(num)) return game.filter((n) => n !== num);
        if (game.length >= 6) return game;
        return [...game, num].sort((a, b) => a - b);
      }),
    );
  }

  function handleSubmitPost(ev: FormEvent) {
    ev.preventDefault();
    setPostError(null);
    if (postCategory === "win_cert" && selectedTicketId === null) {
      setPostError("인증할 QR 당첨 복권을 선택해 주세요.");
      return;
    }
    if (postCategory === "number_share" && sharedGames.some((g) => g.length !== 6)) {
      setPostError("공유할 각 게임의 번호 6개를 모두 선택해 주세요.");
      return;
    }
    createPostMutation.mutate();
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {(
            [
              { id: "all", label: "전체" },
              { id: "win_cert", label: "당첨 인증" },
              { id: "number_share", label: "번호 공유" },
              { id: "free", label: "자유" },
            ] as const
          ).map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setCategory(f.id)}
              className={clsx(
                "rounded-full px-3.5 py-1.5 text-xs font-bold",
                category === f.id
                  ? "bg-[var(--text-primary)] text-[var(--bg-surface)]"
                  : "border border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)]",
              )}
            >
              {f.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-xl bg-[var(--bg-subtle)] p-1">
            {(
              [
                { id: "popular", label: "인기순" },
                { id: "latest", label: "최신순" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setSortOrder(opt.id)}
                className={clsx(
                  "rounded-lg px-2.5 py-1 text-[11px] font-bold transition-colors",
                  sortOrder === opt.id
                    ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                    : "text-[var(--text-secondary)]",
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => {
              if (!user) {
                openAuthModal("글을 작성하고 좋아요를 누르려면 로그인해 주세요.");
                return;
              }
              setComposerOpen(true);
            }}
            className="guna-btn-primary h-9 px-3.5 text-xs"
          >
            <PenLine className="h-3.5 w-3.5" aria-hidden="true" />
            글쓰기
          </button>
        </div>
      </div>

      {feedQuery.isError && <ErrorBanner error={feedQuery.error} />}

      {feedQuery.isLoading ? (
        <div className="guna-card py-12 text-center text-xs text-[var(--text-muted)]">
          피드를 불러오는 중...
        </div>
      ) : (feedQuery.data?.items.length ?? 0) === 0 ? (
        <div className="guna-card py-12 text-center">
          <p className="text-sm font-bold text-[var(--text-primary)]">아직 등록된 글이 없어요</p>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            첫 번째 당첨 인증 또는 응원 글을 남겨보세요!
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {feedQuery.data?.items.map((post) => {
            const commentsOpen = openCommentsPostId === post.id;
            return (
              <article key={post.id} className="guna-card space-y-3 p-4">
                <div className="flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onSelectUser(post.author.user_id)}
                    className="flex min-w-0 items-center gap-2.5 text-left"
                  >
                    <BadgeAvatar
                      nickname={post.author.nickname}
                      avatarUrl={post.author.avatar_url}
                      frameCode={post.author.frame_code}
                      size="sm"
                    />
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="truncate text-xs font-bold text-[var(--text-primary)]">
                          {post.author.nickname}
                        </span>
                        <CompactBadgeTags
                          compactRankTag={post.author.compact_rank_tag}
                          compactTotalTag={post.author.compact_total_tag}
                          bestRank={post.author.best_rank}
                        />
                      </div>
                    </div>
                  </button>
                  <div className="flex items-center gap-1.5">
                    <Badge tone={post.category === "win_cert" ? "emerald" : "slate"}>
                      {CATEGORY_LABEL[post.category] ?? post.category}
                    </Badge>
                    {user?.id === post.author.user_id && (
                      <button
                        type="button"
                        aria-label="게시글 삭제"
                        disabled={deletePostMutation.isPending}
                        onClick={() => deletePostMutation.mutate(post.id)}
                        className="rounded-lg p-1 text-[var(--text-muted)] hover:bg-[var(--danger-soft)] hover:text-rose-500"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    )}
                  </div>
                </div>

                <div>
                  <h3 className="text-sm font-extrabold text-[var(--text-primary)]">
                    {post.title}
                  </h3>
                  <p className="mt-1 whitespace-pre-wrap text-xs leading-relaxed text-[var(--text-secondary)]">
                    {post.content}
                  </p>
                </div>

                {post.verified_rank !== null && post.verified_rank !== undefined && (
                  <div className="guna-subtle flex items-center justify-between px-3 py-2 text-xs">
                    <span className="font-bold text-emerald-600 dark:text-emerald-400">
                      QR 인증 {post.round}회 {post.verified_rank}등
                    </span>
                    {post.verified_net_prize_krw !== null &&
                      post.verified_net_prize_krw !== undefined && (
                        <span className="font-mono font-bold text-[var(--text-primary)] tabular-nums">
                          {formatKrw(post.verified_net_prize_krw)}
                        </span>
                      )}
                  </div>
                )}

                {post.shared_numbers && post.shared_numbers.length > 0 && (
                  <div className="guna-subtle space-y-2 p-3">
                    <div className="space-y-1.5">
                      {post.shared_numbers.map((nums, idx) => (
                        <div
                          key={`${String.fromCharCode(65 + idx)}-${nums.join("-")}`}
                          className="flex flex-wrap items-center gap-1.5"
                        >
                          <span className="w-4 font-mono text-[10px] font-bold text-[var(--text-muted)]">
                            {String.fromCharCode(65 + idx)}
                          </span>
                          <div className="flex flex-wrap gap-1">
                            {nums.map((n) => (
                              <LottoBall key={n} number={n} size="xs" />
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                    <div className="flex flex-wrap gap-1.5 border-t border-[var(--border-default)] pt-2">
                      <button
                        type="button"
                        onClick={() => setOmrGames(post.shared_numbers ?? null)}
                        className="guna-btn-secondary h-7 px-2.5 text-[11px]"
                      >
                        <LayoutGrid className="h-3 w-3" aria-hidden="true" />
                        OMR 보기
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          void handleCopySharedNumbers(post.id, post.shared_numbers ?? []);
                        }}
                        className="guna-btn-secondary h-7 px-2.5 text-[11px]"
                      >
                        {copiedPostId === post.id ? (
                          <>
                            <Check className="h-3 w-3 text-emerald-600" aria-hidden="true" />
                            복사됨
                          </>
                        ) : (
                          <>
                            <Copy className="h-3 w-3" aria-hidden="true" />
                            번호 복사
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                )}

                <div className="flex items-center gap-4 border-t border-[var(--border-default)] pt-2.5 text-xs text-[var(--text-secondary)]">
                  <button
                    type="button"
                    onClick={() => {
                      if (!user) {
                        openAuthModal("좋아요를 누르려면 로그인해 주세요.");
                        return;
                      }
                      likeMutation.mutate(post.id);
                    }}
                    className={clsx(
                      "inline-flex items-center gap-1 font-semibold tabular-nums",
                      post.liked_by_me && "text-rose-500",
                    )}
                  >
                    <Heart
                      className={clsx("h-4 w-4", post.liked_by_me && "fill-current")}
                      aria-hidden="true"
                    />
                    {post.like_count}
                  </button>
                  <button
                    type="button"
                    onClick={() => setOpenCommentsPostId(commentsOpen ? null : post.id)}
                    className={clsx(
                      "inline-flex items-center gap-1 font-semibold tabular-nums",
                      commentsOpen && "text-[var(--brand)]",
                    )}
                  >
                    <MessageSquare className="h-4 w-4" aria-hidden="true" />
                    댓글 {post.comment_count}
                  </button>
                </div>

                {commentsOpen && (
                  <PostCommentsSection postId={post.id} onSelectUser={onSelectUser} />
                )}
              </article>
            );
          })}
        </div>
      )}

      {/* Composer modal */}
      {composerOpen && (
        <dialog
          open
          aria-label="새 글 작성"
          className="fixed inset-0 z-50 m-0 flex h-full w-full max-w-none items-end justify-center border-0 bg-black/50 p-0 sm:items-center sm:p-4"
        >
          <form
            onSubmit={handleSubmitPost}
            className="guna-card max-h-[90vh] w-full max-w-md space-y-3 overflow-y-auto rounded-b-none rounded-t-3xl p-5 sm:rounded-3xl"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-[var(--text-primary)]">새 글 작성</h3>
              <button
                type="button"
                aria-label="닫기"
                onClick={() => setComposerOpen(false)}
                className="rounded-xl p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <div className="grid grid-cols-3 gap-1.5 rounded-xl bg-[var(--bg-subtle)] p-1">
              {(
                [
                  { id: "free", label: "자유" },
                  { id: "number_share", label: "번호 공유" },
                  { id: "win_cert", label: "당첨 인증" },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => {
                    setPostCategory(opt.id);
                    setPostError(null);
                  }}
                  className={clsx(
                    "rounded-lg py-1.5 text-xs font-bold",
                    postCategory === opt.id
                      ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-xs"
                      : "text-[var(--text-secondary)]",
                  )}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {postCategory === "number_share" && (
              <div className="guna-subtle space-y-2.5 p-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  {sharedGames.map((game, idx) => (
                    <button
                      key={`share-${String.fromCharCode(65 + idx)}`}
                      type="button"
                      onClick={() => setActiveShareGame(idx)}
                      className={clsx(
                        "rounded-lg border px-2.5 py-1 text-[11px] font-bold tabular-nums",
                        activeShareGame === idx
                          ? "border-[var(--brand)] bg-[var(--brand-soft)] text-[var(--brand)]"
                          : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-secondary)]",
                      )}
                    >
                      {String.fromCharCode(65 + idx)} ({game.length}/6)
                    </button>
                  ))}
                  {sharedGames.length < 3 && (
                    <button
                      type="button"
                      onClick={() => {
                        setSharedGames((prev) => [...prev, randomSixSorted()]);
                        setActiveShareGame(sharedGames.length);
                      }}
                      className="inline-flex items-center gap-0.5 rounded-lg border border-dashed border-[var(--border-strong)] px-2 py-1 text-[11px] font-semibold text-[var(--text-secondary)]"
                    >
                      <Plus className="h-3 w-3" aria-hidden="true" />
                      추가
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() =>
                      setSharedGames((prev) =>
                        prev.map((g, i) => (i === activeShareGame ? randomSixSorted() : g)),
                      )
                    }
                    className="ml-auto inline-flex items-center gap-1 rounded-lg bg-[var(--bg-surface)] px-2 py-1 text-[11px] font-bold text-[var(--text-secondary)]"
                  >
                    <Dices className="h-3 w-3" aria-hidden="true" />
                    랜덤
                  </button>
                </div>
                <div className="grid grid-cols-9 gap-1">
                  {Array.from({ length: 45 }, (_, i) => i + 1).map((num) => {
                    const picked = sharedGames[activeShareGame]?.includes(num) ?? false;
                    return (
                      <button
                        key={num}
                        type="button"
                        onClick={() => toggleShareNumber(num)}
                        className={clsx(
                          "flex h-7 items-center justify-center rounded-md font-mono text-[11px] font-bold tabular-nums",
                          picked
                            ? "bg-[var(--brand)] text-white"
                            : "bg-[var(--bg-surface)] text-[var(--text-primary)]",
                        )}
                      >
                        {num}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {postCategory === "win_cert" && (
              <div className="guna-subtle space-y-2 p-3">
                {wonTicketsQuery.isLoading ? (
                  <p className="text-xs text-[var(--text-muted)]">QR 당첨 기록 확인 중...</p>
                ) : verifiedWinTickets.length === 0 ? (
                  <div className="space-y-2 text-center">
                    <p className="text-xs text-[var(--text-secondary)]">
                      아직 인증 가능한 QR 당첨 복권이 없어요.
                    </p>
                    <button
                      type="button"
                      onClick={() => {
                        setComposerOpen(false);
                        onGoToQrScan();
                      }}
                      className="guna-btn-secondary h-8 px-3 text-xs"
                    >
                      <QrCode className="h-3.5 w-3.5" aria-hidden="true" />
                      QR 스캔하러 가기
                    </button>
                  </div>
                ) : (
                  <div className="space-y-1.5">
                    <p className="text-[11px] font-semibold text-[var(--text-secondary)]">
                      인증할 QR 당첨 복권을 선택해 주세요
                    </p>
                    {verifiedWinTickets.map((ticket) => {
                      const active = selectedTicketId === ticket.id;
                      return (
                        <button
                          key={ticket.id}
                          type="button"
                          onClick={() => setSelectedTicketId(ticket.id)}
                          className={clsx(
                            "flex w-full items-center justify-between rounded-xl border px-3 py-2 text-left text-xs",
                            active
                              ? "border-emerald-500 bg-[var(--success-soft)] font-bold"
                              : "border-[var(--border-default)] bg-[var(--bg-surface)]",
                          )}
                        >
                          <span>
                            제 {ticket.round}회 · {ticket.best_rank}등
                          </span>
                          <span className="font-mono font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                            {formatKrw(ticket.total_net_prize_krw)}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            <input
              type="text"
              required
              maxLength={120}
              value={postTitle}
              onChange={(e) => setPostTitle(e.target.value)}
              placeholder="제목"
              className="guna-input"
            />
            <textarea
              required
              rows={4}
              maxLength={3000}
              value={postContent}
              onChange={(e) => setPostContent(e.target.value)}
              placeholder="이번 주 기운이나 당첨 소감, 응원 메시지를 나눠보세요."
              className="guna-input resize-none"
            />
            {postError && <p className="text-xs text-rose-500">{postError}</p>}
            <button
              type="submit"
              disabled={createPostMutation.isPending}
              className="guna-btn-primary h-11 w-full text-sm"
            >
              {createPostMutation.isPending ? "등록 중..." : "등록하기"}
            </button>
          </form>
        </dialog>
      )}
      {omrGames && (
        <OmrSlipView
          open={true}
          onClose={() => setOmrGames(null)}
          games={omrGames}
          title="공유 번호 OMR 마킹 뷰"
          subtitle="커뮤니티에서 공유된 번호를 종이 용지 위치 그대로 확인해 보세요."
        />
      )}
    </div>
  );
}
