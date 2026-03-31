import { Grid, Stack, Typography } from "@mui/material";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useStates, useStatesTop } from "../api/hooks";
import { ChartCard } from "../components/charts/ChartCard";
import { StatCard } from "../components/StatCard";
import { ErrorState, LoadingState } from "../components/States";

export function ProductionTrends() {
  const topBreweries = useStatesTop("brewery_count", 15);
  const topDensity = useStatesTop("breweries_per_100k", 15);
  const allStates = useStates();

  const isLoading = topBreweries.isLoading || topDensity.isLoading || allStates.isLoading;
  const isError = topBreweries.isError || topDensity.isError || allStates.isError;

  if (isLoading) return <LoadingState message="Loading brewery data..." />;
  if (isError) {
    return (
      <ErrorState
        message="Failed to load data"
        onRetry={() => { topBreweries.refetch(); topDensity.refetch(); allStates.refetch(); }}
      />
    );
  }

  const brewData = topBreweries.data ?? [];
  const densityData = topDensity.data ?? [];
  const states = allStates.data ?? [];

  const totalBreweries = states.reduce((s, r) => s + (r.brewery_count ?? 0), 0);
  const topState = brewData[0];
  const topDensityState = densityData[0];
  const avgDensity = states.length > 0
    ? states.reduce((s, r) => s + (r.breweries_per_100k ?? 0), 0) / states.length
    : 0;

  const horizontalData = [...brewData].reverse();

  const densityVsCount = densityData.map((d) => ({
    state_name: d.state_name ?? d.state_key,
    brewery_count: d.brewery_count ?? 0,
    breweries_per_100k: d.breweries_per_100k ?? 0,
  }));

  return (
    <Stack spacing={3}>
      <Typography variant="h5">Brewery Rankings & Density</Typography>

      <Grid container spacing={2}>
        <Grid item xs={12} sm={4}>
          <StatCard
            label="Total US Breweries"
            value={totalBreweries.toLocaleString()}
            helper={`Across ${states.length} states`}
          />
        </Grid>
        <Grid item xs={12} sm={4}>
          <StatCard
            label="Most Breweries"
            value={topState?.state_name ?? "N/A"}
            helper={topState ? `${topState.brewery_count?.toLocaleString()} breweries` : undefined}
          />
        </Grid>
        <Grid item xs={12} sm={4}>
          <StatCard
            label="Highest Density"
            value={topDensityState?.state_name ?? "N/A"}
            helper={
              topDensityState?.breweries_per_100k != null
                ? `${topDensityState.breweries_per_100k.toFixed(1)} per 100k`
                : undefined
            }
          />
        </Grid>
      </Grid>

      <ChartCard title="Top 15 States by Brewery Count">
        <ResponsiveContainer width="100%" height={500}>
          <BarChart data={horizontalData} layout="vertical" margin={{ left: 90, right: 24, top: 8, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} />
            <XAxis type="number" />
            <YAxis type="category" dataKey="state_name" width={86} tick={{ fontSize: 12 }} />
            <Tooltip formatter={(v: number) => [v.toLocaleString(), "Breweries"]} />
            <Bar dataKey="brewery_count" fill="#0B5FAE" name="Brewery Count" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      <Grid container spacing={2}>
        <Grid item xs={12} md={6}>
          <ChartCard title="Top 15 States by Density (per 100k)" subtitle={`National avg: ${avgDensity.toFixed(1)} per 100k`}>
            <ResponsiveContainer width="100%" height={350}>
              <BarChart data={densityData} margin={{ left: 8, right: 8, top: 8, bottom: 60 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="state_name" angle={-45} textAnchor="end" interval={0} tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip formatter={(v: number) => [`${Number(v).toFixed(1)} per 100k`, "Brewery Density"]} />
                <Bar dataKey="breweries_per_100k" fill="#B45309" name="Breweries per 100k" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>
        </Grid>
        <Grid item xs={12} md={6}>
          <ChartCard title="Density vs Raw Count" subtitle="Top density states: raw count vs per-capita">
            <ResponsiveContainer width="100%" height={350}>
              <ComposedChart data={densityVsCount} margin={{ left: 8, right: 8, top: 8, bottom: 60 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="state_name" angle={-45} textAnchor="end" interval={0} tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" />
                <YAxis yAxisId="right" orientation="right" />
                <Tooltip />
                <Legend />
                <Bar yAxisId="left" dataKey="brewery_count" fill="#0B5FAE" name="Count" radius={[4, 4, 0, 0]} />
                <Line yAxisId="right" type="monotone" dataKey="breweries_per_100k" stroke="#B45309" name="Per 100k" strokeWidth={2} dot={{ r: 3 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </ChartCard>
        </Grid>
      </Grid>
    </Stack>
  );
}

export default ProductionTrends;
