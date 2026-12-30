// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { useQuery } from "@tanstack/react-query";
import { api } from "./client";

export interface SiteWeather {
  site_id: number;
  forecast_at: string | null;
  actual_until: string | null;
}

export const useWeatherStatus = () =>
  useQuery({
    queryKey: ["weather", "status"],
    queryFn: () => api<SiteWeather[]>("/weather/status"),
    refetchInterval: 60_000,
  });
