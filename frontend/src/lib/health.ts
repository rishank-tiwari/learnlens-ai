import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "@/lib/api-client";
import type { HealthResponse } from "@/types";

export const HEALTH_QUERY_KEY = ["system", "health"] as const;

export function fetchHealthStatus(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health");
}

export function useHealthQuery() {
  return useQuery({
    queryKey: HEALTH_QUERY_KEY,
    queryFn: fetchHealthStatus,
    staleTime: 30_000,
    refetchInterval: 60_000,
    retry: 1,
  });
}