import { ApiError } from "@/types";

const RAW_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").trim();

export const API_V1_BASE = RAW_BASE_URL
  ? `${RAW_BASE_URL.replace(/\/+$/, "")}/api/v1`
  : "/api/v1";

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

let inMemoryCsrfToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${escaped}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

export interface ApiRequestOptions extends RequestInit {
  timeoutMs?: number;
  skipAuthRedirect?: boolean;
}

function friendlyStatusFallback(status: number): string {
  if (status === 401) return "Please sign in to continue.";
  if (status === 403) return "You do not have permission to perform this action.";
  if (status === 404) return "We couldn't find that item. It may have been removed.";
  if (status === 409) {
    return "This information matches an existing record. Please check for duplicates.";
  }
  if (status === 422) {
    return "Please review the highlighted information and try again.";
  }
  if (status === 429) {
    return "Too many attempts were made. Please wait a few minutes and try again.";
  }
  if (status === 504) {
    return "The request took too long to finish. Please try again.";
  }
  if (status >= 500) {
    return "We couldn't save your changes right now. Please try again in a moment.";
  }
  return "We couldn't complete that request. Please try again.";
}

export async function apiRequest<T>(
  path: string,
  options?: ApiRequestOptions
): Promise<T> {
  const {
    timeoutMs,
    signal: externalSignal,
    skipAuthRedirect,
    ...fetchOptions
  } = options ?? {};
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${API_V1_BASE}${normalizedPath}`;
  const method = (fetchOptions.method ?? "GET").toUpperCase();

  const headers = new Headers(fetchOptions.headers);
  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }
  if (fetchOptions.body && !(fetchOptions.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!SAFE_METHODS.has(method) && !headers.has("X-CSRF-Token")) {
    const csrf = readCookie("ll_csrf") ?? inMemoryCsrfToken;
    if (csrf) {
      headers.set("X-CSRF-Token", csrf);
    }
  }

  const controller = new AbortController();
  let timedOut = false;
  let timer: number | undefined;

  if (timeoutMs && timeoutMs > 0) {
    timer = window.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);
  }

  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener("abort", () => controller.abort(), { once: true });
    }
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...fetchOptions,
      method,
      headers,
      credentials: "include",
      signal: controller.signal,
    });
  } catch {
    if (timedOut) {
      throw new ApiError(
        "The request took too long to respond. Your assessment settings are safe. Please try again.",
        504
      );
    }
    throw new ApiError(
      "We couldn't reach LearnLens right now. Your information has not been lost. Please try again.",
      0
    );
  } finally {
    if (timer !== undefined) {
      window.clearTimeout(timer);
    }
  }

  if (!response.ok) {
    if (response.status === 401 && !skipAuthRedirect && unauthorizedHandler) {
      unauthorizedHandler();
    }
    let detail = friendlyStatusFallback(response.status);
    try {
      const errorBody = (await response.json()) as { detail?: string };
      if (typeof errorBody?.detail === "string" && errorBody.detail.trim()) {
        detail = errorBody.detail;
      }
    } catch {
      // Keep teacher-friendly fallback message.
    }
    throw new ApiError(detail, response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}
