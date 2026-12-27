import { ApiError } from "@/types";

const RAW_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").trim();

export const API_V1_BASE = RAW_BASE_URL
  ? `${RAW_BASE_URL.replace(/\/+$/, "")}/api/v1`
  : "/api/v1";

export interface ApiRequestOptions extends RequestInit {
  timeoutMs?: number;
}

function friendlyStatusFallback(status: number): string {
  if (status === 404) return "We couldn't find that item. It may have been removed.";
  if (status === 409) {
    return "This information matches an existing record. Please check for duplicates.";
  }
  if (status === 422) {
    return "Please review the highlighted information and try again.";
  }
  if (status === 429) {
    return "The AI service is temporarily busy or has reached its quota limit. Please try again later.";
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
  const { timeoutMs, signal: externalSignal, ...fetchOptions } = options ?? {};
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${API_V1_BASE}${normalizedPath}`;

  const headers = new Headers(fetchOptions.headers);
  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }
  if (fetchOptions.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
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
      headers,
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