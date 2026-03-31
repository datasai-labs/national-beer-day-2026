import { z } from "zod";

export const HealthSchema = z.object({
  status: z.string(),
  configured: z.boolean(),
  catalog: z.string(),
});

export const OverviewKpisSchema = z.object({
  total_breweries: z.coerce.number(),
  total_states: z.coerce.number(),
  avg_breweries_per_100k: z.coerce.number().nullable(),
  total_economic_impact: z.coerce.number().nullable(),
  total_production_barrels: z.coerce.number().nullable(),
  avg_gallons_per_adult: z.coerce.number().nullable(),
});

export const StateSummarySchema = z.object({
  state_key: z.string(),
  state_name: z.string().nullable().optional(),
  brewery_count: z.coerce.number(),
  type_variety: z.coerce.number().nullable().optional(),
  craft_breweries: z.coerce.number().nullable().optional(),
  economic_impact_million_usd: z.coerce.number().nullable().optional(),
  production_barrels: z.coerce.number().nullable().optional(),
  gallons_per_21plus_adult: z.coerce.number().nullable().optional(),
  population_total: z.coerce.number().nullable().optional(),
  state_fips: z.string().nullable().optional(),
  avg_temp_f: z.coerce.number().nullable().optional(),
  annual_precip_inches: z.coerce.number().nullable().optional(),
  breweries_per_100k: z.coerce.number().nullable().optional(),
  production_per_capita: z.coerce.number().nullable().optional(),
  economic_impact_per_capita: z.coerce.number().nullable().optional(),
  beer_tier: z.string().nullable().optional(),
  ai_insight: z.string().nullable().optional(),
});

export const BreweryTypeNationalSchema = z.object({
  brewery_type: z.string(),
  total_count: z.coerce.number(),
  pct_of_national: z.coerce.number().nullable().optional(),
});

export const BreweryTypeByStateSchema = z.object({
  state_key: z.string(),
  state_name: z.string().nullable().optional(),
  brewery_type: z.string(),
  count: z.coerce.number(),
  pct_of_state_total: z.coerce.number().nullable().optional(),
});

export const ClimateCorrelationSchema = z.object({
  state_key: z.string(),
  state_name: z.string().nullable().optional(),
  brewery_count: z.coerce.number().nullable().optional(),
  breweries_per_100k: z.coerce.number().nullable().optional(),
  population_total: z.coerce.number().nullable().optional(),
  economic_impact_million_usd: z.coerce.number().nullable().optional(),
  economic_impact_per_capita: z.coerce.number().nullable().optional(),
  production_barrels: z.coerce.number().nullable().optional(),
  production_per_capita: z.coerce.number().nullable().optional(),
  gallons_per_21plus_adult: z.coerce.number().nullable().optional(),
  avg_temp_f: z.coerce.number().nullable().optional(),
  max_temp_f: z.coerce.number().nullable().optional(),
  min_temp_f: z.coerce.number().nullable().optional(),
  annual_precip_inches: z.coerce.number().nullable().optional(),
});

export type Health = z.infer<typeof HealthSchema>;
export type OverviewKpis = z.infer<typeof OverviewKpisSchema>;
export type StateSummary = z.infer<typeof StateSummarySchema>;
export type BreweryTypeNational = z.infer<typeof BreweryTypeNationalSchema>;
export type BreweryTypeByState = z.infer<typeof BreweryTypeByStateSchema>;
export type ClimateCorrelation = z.infer<typeof ClimateCorrelationSchema>;
