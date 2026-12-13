import createClient from "openapi-fetch";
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

export const api = createClient<paths>({
  baseUrl: "",
});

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
