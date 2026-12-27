import { ApiProblemError, api, unwrap } from "@/api/client";
import { BadgeAvatar, BadgeProgressCard, CompactBadgeTags } from "@/components/BadgeAvatar";
import { LottoBall } from "@/components/LottoBall";
import { Badge, ErrorBanner } from "@/components/UiPrimitives";
import { useAuth } from "@/lib/auth";
import { formatKrw } from "@/lib/format";
import type { LocalLedgerSummary } from "@/lib/localLedger";
import { type ThemeMode, useTheme } from "@/lib/theme";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import {
  Heart,
  LogIn,
  LogOut,
  MessageSquare,
  Monitor,
  Moon,
  PenLine,
  Sun,
  User,
  Users,
  X,
} from "lucide-react";
import { type FormEvent, useState } from "react";

type SubTab = "profile" | "feed";
type CategoryFilter = "all" | "win_cert" | "number_share" | "free";

const CATEGORY_LABEL: Record<string, string> = {
  win_cert: "당첨 인증",
  number_share: "번호 공유",
  free: "자유",
};

export function MyCommunityTab({
  localSummary,
  onGoToLedger,
}: {
  localSummary: LocalLedgerSummary;
  onGoToLedger: () => void;
}) {
  const [sub, setSub] = useState<SubTab>("profile");

  return (
    <div className="space-y-4">
      <div className="guna-card grid grid-cols-2 gap-1 p-1.5">
        <button
          type="button"
          onClick={() => setSub("profile")}
          className={clsx(
            "flex h-10 items-center justify-center gap-1.5 rounded-xl text-xs font-bold transition-colors sm:text-sm",
            sub === "profile"
              ? "bg-[var(--brand)] text-white shadow-xs"
              : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]",
          )}
        >
          <User className="h-4 w-4" aria-hidden="true" />
          MY 프로필 · 배지
        </button>
        <button
          type="button"
          onClick={() => setSub("feed")}
          className={clsx(
            "flex h-10 items-center justify-center gap-1.5 rounded-xl text-xs font-bold transition-colors sm:text-sm",
            sub === "feed"
              ? "bg-[var(--brand)] text-white shadow-xs"
              : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]",
          )}
        >
          <Users className="h-4 w-4" aria-hidden="true" />
          당첨 인증 피드
        </button>
      </div>

      {sub === "profile" ? (
        <ProfilePanel localSummary={localSummary} onGoToLedger={onGoToLedger} />
      ) : (
        <CommunityFeedPanel />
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

function CommunityFeedPanel() {
  const { user, openAuthModal } = useAuth();
  const qc = useQueryClient();
  const [category, setCategory] = useState<CategoryFilter>("all");
  const [composerOpen, setComposerOpen] = useState(false);
  const [selectedUserId, setSelectedUserId] = useState<number | null>(null);

  const [postCategory, setPostCategory] = useState<"free" | "number_share">("free");
  const [postTitle, setPostTitle] = useState("");
  const [postContent, setPostContent] = useState("");
  const [postError, setPostError] = useState<string | null>(null);

  const feedQuery = useQuery({
    queryKey: ["community", "posts", category, user?.id],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/community/posts", {
          params: {
            query: {
              category: category === "all" ? undefined : category,
              limit: 30,
            },
          },
        }),
      ),
  });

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

  const likeMutation = useMutation({
    mutationFn: async (postId: number) =>
      unwrap(
        await api.POST("/api/v1/community/posts/{post_id}/like", {
          params: { path: { post_id: postId } },
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["community", "posts"] }),
  });

  const createPostMutation = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.POST("/api/v1/community/posts", {
          body: {
            category: postCategory,
            title: postTitle.trim(),
            content: postContent.trim(),
          },
        }),
      ),
    onSuccess: () => {
      setComposerOpen(false);
      setPostTitle("");
      setPostContent("");
      setPostError(null);
      qc.invalidateQueries({ queryKey: ["community", "posts"] });
    },
    onError: (err) => {
      setPostError(err instanceof ApiProblemError ? err.detail : "게시글 작성에 실패했습니다.");
    },
  });

  function handleSubmitPost(ev: FormEvent) {
    ev.preventDefault();
    setPostError(null);
    createPostMutation.mutate();
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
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
          {feedQuery.data?.items.map((post) => (
            <article key={post.id} className="guna-card space-y-3 p-4">
              <div className="flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedUserId(post.author.user_id)}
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
                <Badge tone={post.category === "win_cert" ? "emerald" : "slate"}>
                  {CATEGORY_LABEL[post.category] ?? post.category}
                </Badge>
              </div>

              <div>
                <h3 className="text-sm font-extrabold text-[var(--text-primary)]">{post.title}</h3>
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
                <div className="space-y-1.5">
                  {post.shared_numbers.map((nums) => (
                    <div key={nums.join("-")} className="flex flex-wrap gap-1">
                      {nums.map((n) => (
                        <LottoBall key={n} number={n} size="xs" />
                      ))}
                    </div>
                  ))}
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
                <span className="inline-flex items-center gap-1 tabular-nums">
                  <MessageSquare className="h-4 w-4" aria-hidden="true" />
                  {post.comment_count}
                </span>
              </div>
            </article>
          ))}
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
            className="guna-card w-full max-w-md space-y-3 rounded-b-none rounded-t-3xl p-5 sm:rounded-3xl"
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
            <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-[var(--bg-subtle)] p-1">
              <button
                type="button"
                onClick={() => setPostCategory("free")}
                className={clsx(
                  "rounded-lg py-1.5 text-xs font-bold",
                  postCategory === "free"
                    ? "bg-[var(--bg-surface)] text-[var(--text-primary)]"
                    : "text-[var(--text-secondary)]",
                )}
              >
                자유
              </button>
              <button
                type="button"
                onClick={() => setPostCategory("number_share")}
                className={clsx(
                  "rounded-lg py-1.5 text-xs font-bold",
                  postCategory === "number_share"
                    ? "bg-[var(--bg-surface)] text-[var(--text-primary)]"
                    : "text-[var(--text-secondary)]",
                )}
              >
                번호 공유 (준비 중)
              </button>
            </div>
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
              placeholder="이번 주 기운이나 응원 메시지를 나눠보세요."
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

      {/* Public mini-profile modal */}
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
