import { Grid, Typography } from "@mui/material";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, PieChart, Pie, Cell, ComposedChart, Line,
} from "recharts";

import { useOverview, useStatesTop, useBreweryTypesNational } from "../api/hooks";
import { StatCard } from "../components/StatCard";
import { ChartCard } from "../components/charts/ChartCard";
import { LoadingState, ErrorState } from "../components/States";

const PIE_COLORS = ["#B45309", "#0B5FAE", "#16A34A", "#D97706", "#DC2626", "#7C3AED", "#0891B2", "#64748B"];

function fmtNum(val: number | null | undefined): string {
  if (val == null) return "--";
  return val.toLocaleString();
}

function fmtDec(val: number | null | undefined, digits = 1): string {
  if (val == null) return "--";
  return val.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function fmtDollars(millionUsd: number | null | undefined): string {
  if (millionUsd == null) return "--";
  if (millionUsd >= 1000) return `$${(millionUsd / 1000).toFixed(1)}B`;
  return `$${millionUsd.toFixed(1)}M`;
}

export function Overview() {
  const overview = useOverview();
  const topDensity = useStatesTop("breweries_per_100k", 10);
  const breweryTypes = useBreweryTypesNational();
  const topImpact = useStatesTop("economic_impact_million_usd", 15);

  const isLoading = overview.isLoading || topDensity.isLoading || breweryTypes.isLoading || topImpact.isLoading;
  const firstError = overview.error || topDensity.error || breweryTypes.error || topImpact.error;

  if (isLoading) return <LoadingState />;
  if (firstError) {
    return (
      <ErrorState
        message={firstError.message}
        onRetry={() => {
          overview.refetch();
          topDensity.refetch();
          breweryTypes.refetch();
          topImpact.refetch();
        }}
      />
    );
  }

  const kpi = overview.data;

  return (
    <>
      <Typography variant="h5" sx={{ mb: 3 }}>Overview</Typography>

      <Grid container spacing={3} sx={{ mb: 3 }}>
        <Grid item xs={6} md={4} lg={2}>
          <StatCard label="Total Breweries" value={fmtNum(kpi?.total_breweries)} />
        </Grid>
        <Grid item xs={6} md={4} lg={2}>
          <StatCard label="States Covered" value={fmtNum(kpi?.total_states)} />
        </Grid>
        <Grid item xs={6} md={4} lg={2}>
          <StatCard label="Avg Breweries per 100k" value={fmtDec(kpi?.avg_breweries_per_100k)} />
        </Grid>
        <Grid item xs={6} md={4} lg={2}>
          <StatCard label="Total Economic Impact" value={fmtDollars(kpi?.total_economic_impact)} />
        </Grid>
        <Grid item xs={6} md={4} lg={2}>
          <StatCard label="Total Production (bbl)" value={fmtNum(kpi?.total_production_barrels)} />
        </Grid>
        <Grid item xs={6} md={4} lg={2}>
          <StatCard label="Avg Gallons per Adult" value={fmtDec(kpi?.avg_gallons_per_adult)} />
        </Grid>
      </Grid>

      <Grid container spacing={3} sx={{ mb: 3 }}>
        <Grid item xs={12} md={6}>
          <ChartCard title="Top 10 States by Breweries per 100k">
            <ResponsiveContainer width="100%" height={350}>
              <BarChart layout="vertical" data={topDensity.data}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" />
                <YAxis dataKey="state_name" type="category" width={110} tick={{ fontSize: 12 }} />
                <Tooltip formatter={(v: number) => v.toLocaleString(undefined, { maximumFractionDigits: 1 })} />
                <Bar dataKey="breweries_per_100k" fill="#B45309" name="Breweries per 100k" />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>
        </Grid>

        <Grid item xs={12} md={6}>
          <ChartCard title="Brewery Type Distribution">
            <ResponsiveContainer width="100%" height={350}>
              <PieChart>
                <Pie
                  data={breweryTypes.data}
                  dataKey="total_count"
                  nameKey="brewery_type"
                  cx="50%"
                  cy="50%"
                  outerRadius={120}
                  label={({ brewery_type, pct_of_national }: Record<string, unknown>) =>
                    `${brewery_type} (${pct_of_national != null ? Number(pct_of_national).toFixed(1) : "?"}%)`
                  }
                >
                  {breweryTypes.data?.map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v: number) => v.toLocaleString()} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </ChartCard>
        </Grid>
      </Grid>

      <ChartCard title="Economic Impact vs Brewery Count" subtitle="Top 15 states by economic impact">
        <ResponsiveContainer width="100%" height={350}>
          <ComposedChart data={topImpact.data}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="state_name" tick={{ fontSize: 11 }} angle={-35} textAnchor="end" height={60} />
            <YAxis yAxisId="left" tick={{ fontSize: 12 }} label={{ value: "Impact ($M)", angle: -90, position: "insideLeft" }} />
            <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 12 }} label={{ value: "Breweries", angle: 90, position: "insideRight" }} />
            <Tooltip formatter={(v: number, name: string) => [v.toLocaleString(), name]} />
            <Legend />
            <Bar yAxisId="left" dataKey="economic_impact_million_usd" fill="#0B5FAE" name="Economic Impact ($M)" />
            <Line yAxisId="right" dataKey="brewery_count" stroke="#B45309" name="Brewery Count" strokeWidth={2} dot={{ r: 3 }} />
          </ComposedChart>
        </ResponsiveContainer>
      </ChartCard>
    </>
  );
}
