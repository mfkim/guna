import createClient from "openapi-fetch";
import type { paths } from "./schema";

export interface ProblemDetails {
  type?: string;
  title: string;
  status: number;
  detail: string;
  instance?: string;
}

export class ApiProblemError extends Error {
  readonly status: number;
  readonly title: string;
  readonly detail: string;

  constructor(problem: ProblemDetails) {
    super(problem.detail || problem.title);
    this.name = "ApiProblemError";
    this.status = problem.status;
    this.title = problem.title;
    this.detail = problem.detail;
  }
}

let inMemoryAccessToken: string | null = null;

export function setAccessToken(token: string | null): void {
  inMemoryAccessToken = token;
}

export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

const resolvedBaseUrl =
  typeof window !== "undefined" && window.location?.origin
    ? window.location.origin
    : "http://localhost";

export const api = createClient<paths>({
  baseUrl: resolvedBaseUrl,
  credentials: "include",
  fetch: (request) => globalThis.fetch(request),
});

api.use({
  onRequest({ request }) {
    if (inMemoryAccessToken) {
      request.headers.set("Authorization", `Bearer ${inMemoryAccessToken}`);
    }
    return request;
  },
});

export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || !result.response.ok) {
    const err = result.error as Partial<ProblemDetails> | undefined;
    throw new ApiProblemError({
      status: err?.status ?? result.response.status,
      title: err?.title ?? result.response.statusText ?? "요청 오류",
      detail: err?.detail ?? "서버 요청을 처리하지 못했습니다.",
    });
  }
  if (result.data === undefined) {
    throw new Error("서버 응답 본문이 비어 있습니다.");
  }
  return result.data;
}
