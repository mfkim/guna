import createClient, { type Middleware } from "openapi-fetch";
import type { paths } from "./schema";

export interface ProblemDetail {
  type?: string;
  title?: string;
  status?: number;
  detail?: string;
  instance?: string;
}

export class ApiProblemError extends Error {
  readonly status: number;
  readonly title: string;
  readonly detail: string;
  readonly problemType: string;

  constructor(problem: ProblemDetail, fallbackStatus: number) {
    const title = problem.title ?? `HTTP ${fallbackStatus}`;
    const detail = problem.detail ?? "요청을 처리하는 중 오류가 발생했습니다.";
    super(`${title}: ${detail}`);
    this.name = "ApiProblemError";
    this.status = problem.status ?? fallbackStatus;
    this.title = title;
    this.detail = detail;
    this.problemType = problem.type ?? "about:blank";
  }
}

// Access tokens stay strictly in memory (HttpOnly cookie handles session persistence).
let memoryAccessToken: string | null = null;

export function setAccessToken(token: string | null): void {
  memoryAccessToken = token;
}

export function getAccessToken(): string | null {
  return memoryAccessToken;
}

const authMiddleware: Middleware = {
  onRequest({ request }) {
    if (memoryAccessToken && !request.headers.has("Authorization")) {
      request.headers.set("Authorization", `Bearer ${memoryAccessToken}`);
    }
    return request;
  },
};

const resolvedBaseUrl =
  typeof window !== "undefined" && window.location.origin && window.location.origin !== "null"
    ? window.location.origin
    : "http://localhost";

export const api = createClient<paths>({
  baseUrl: resolvedBaseUrl,
  credentials: "include",
  fetch: (request) => globalThis.fetch(request),
});

api.use(authMiddleware);

export function unwrap<T>(result: {
  data?: T;
  error?: unknown;
  response: Response;
}): T {
  if (result.error !== undefined || !result.response.ok || result.data === undefined) {
    const problem =
      typeof result.error === "object" && result.error !== null
        ? (result.error as ProblemDetail)
        : {};
    throw new ApiProblemError(problem, result.response.status);
  }
  return result.data;
}
