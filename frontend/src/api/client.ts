// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { QueryClient, useQuery } from "@tanstack/react-query";

/** One rejected input: the field and a code such as "missing" or "period_overlap". */
export interface FieldProblem {
  field: string | null;
  code: string;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly problems: FieldProblem[] = [],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface ErrorBody {
  detail?: string | { loc: (string | number)[]; type: string }[];
  code?: string;
  field?: string | null;
}

async function toApiError(response: Response): Promise<ApiError> {
  const body = (await response.json().catch(() => ({}))) as ErrorBody;
  if (Array.isArray(body.detail)) {
    const problems = body.detail.map(({ loc, type }) => ({ field: String(loc[1] ?? ""), code: type }));
    return new ApiError(response.status, response.statusText, problems);
  }
  return new ApiError(
    response.status,
    body.detail ?? response.statusText,
    body.code ? [{ field: body.field ?? null, code: body.code }] : [],
  );
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(`/api${path}`, { ...init, headers });
  if (response.status === 401 && path !== "/login" && path !== "/me") {
    // the session ended while the app was open: the guard shows the login page
    void queryClient.invalidateQueries({ queryKey: ["me"] });
  }
  if (!response.ok) {
    const error = await toApiError(response);
    // the organization began to require it while the app was open: the guard leads to it
    if (error.problems[0]?.code === "second_factor_needed") {
      void queryClient.invalidateQueries({ queryKey: ["me"] });
    }
    throw error;
  }
  return response;
}

/** Calls the backend; a non-2xx answer becomes an ApiError. */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await send(path, init);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Calls the backend and saves the answer as a file, under the answer's own name if it has one. */
export async function download(path: string, fileName: string, init: RequestInit = {}) {
  const response = await send(path, init);
  const given = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "")?.[1];
  const blob = await response.blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = given ?? fileName;
  link.click();
  URL.revokeObjectURL(link.href);
}

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status < 500),
    },
  },
});

export interface Health {
  status: string;
  version: string;
}

export const useHealth = () =>
  useQuery({ queryKey: ["health"], queryFn: () => api<Health>("/health"), refetchInterval: 60_000 });
