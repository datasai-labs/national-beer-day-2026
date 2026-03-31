import { useQuery } from "@tanstack/react-query";
import { z } from "zod";

import { apiGet, toQuery } from "./client";
import {
  HealthSchema, OverviewKpisSchema, StateSummarySchema,
  BreweryTypeNationalSchema, BreweryTypeByStateSchema,
  ClimateCorrelationSchema,
} from "./types";

function parse<S extends z.ZodTypeAny>(schema: S, data: unknown): z.infer<S> {
  const result = schema.safeParse(data);
  if (!result.success) {
    console.error("Zod validation failed:", result.error.message);
    throw new Error(`Validation failed: ${result.error.message}`);
  }
  return result.data;
}

function parseArray<S extends z.ZodTypeAny>(schema: S, data: unknown): z.infer<S>[] {
  if (!Array.isArray(data)) throw new Error("Expected array response");
  return data.map((item) => parse(schema, item));
}

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: async ({ signal }) => parse(HealthSchema, await apiGet("/api/v1/health", signal)),
  });
}

export function useOverview() {
  return useQuery({
    queryKey: ["overview"],
    queryFn: async ({ signal }) => parse(OverviewKpisSchema, await apiGet("/api/v1/overview", signal)),
  });
}

export function useStates() {
  return useQuery({
    queryKey: ["states"],
    queryFn: async ({ signal }) => parseArray(StateSummarySchema, await apiGet("/api/v1/states", signal)),
  });
}

export function useStatesTop(metric: string, limit = 10) {
  return useQuery({
    queryKey: ["states-top", metric, limit],
    queryFn: async ({ signal }) =>
      parseArray(StateSummarySchema, await apiGet(`/api/v1/states/top${toQuery({ metric, limit })}`, signal)),
  });
}

export function useBreweryTypesNational() {
  return useQuery({
    queryKey: ["brewery-types-national"],
    queryFn: async ({ signal }) =>
      parseArray(BreweryTypeNationalSchema, await apiGet("/api/v1/brewery-types", signal)),
  });
}

export function useBreweryTypesByState() {
  return useQuery({
    queryKey: ["brewery-types-by-state"],
    queryFn: async ({ signal }) =>
      parseArray(BreweryTypeByStateSchema, await apiGet("/api/v1/brewery-types/by-state", signal)),
  });
}

export function useClimateCorrelation() {
  return useQuery({
    queryKey: ["climate-correlation"],
    queryFn: async ({ signal }) =>
      parseArray(ClimateCorrelationSchema, await apiGet("/api/v1/climate/correlation", signal)),
  });
}
