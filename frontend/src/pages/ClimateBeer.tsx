import { useMemo } from "react";
import { Box, Grid, Paper, Stack, Typography } from "@mui/material";
import {
  ScatterChart, Scatter, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, ReferenceLine,
  RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar,
  BarChart, Bar,
} from "recharts";

import { useClimateCorrelation, useStates } from "../api/hooks";
import { ChartCard } from "../components/charts/ChartCard";
import { LoadingState, ErrorState } from "../components/States";
import type { ClimateCorrelation } from "../api/types";

const RADAR_COLORS = ["#B45309", "#0B5FAE", "#16A34A", "#D97706", "#DC2626"];

function num(v: number | null | undefined): number {
  return v ?? 0;
}

function fmtDec(v: number | null | undefined, digits = 1): string {
  if (v == null) return "--";
  return v.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function median(values: number[]): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 !== 0 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function normalize(value: number, min: number, max: number): number {
  if (max === min) return 50;
  return ((value - min) / (max - min)) * 100;
}

function TempDensityTooltip({ active, payload }: { active?: boolean; payload?: Array<{ payload: ClimateCorrelation }> }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <Paper sx={{ p: 1.5 }} elevation={3}>
      <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>{d.state_name ?? d.state_key}</Typography>
      <Typography variant="body2">Avg Temp: {fmtDec(d.avg_temp_f)}&deg;F</Typography>
      <Typography variant="body2">Breweries/100k: {fmtDec(d.breweries_per_100k, 2)}</Typography>
    </Paper>
  );
}

function PrecipProdTooltip({ active, payload }: { active?: boolean; payload?: Array<{ payload: ClimateCorrelation }> }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <Paper sx={{ p: 1.5 }} elevation={3}>
      <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>{d.state_name ?? d.state_key}</Typography>
      <Typography variant="body2">Precipitation: {fmtDec(d.annual_precip_inches)} in</Typography>
      <Typography variant="body2">Production/Capita: {fmtDec(d.production_per_capita, 3)} bbl</Typography>
    </Paper>
  );
}

function buildComparisonData(data: ClimateCorrelation[]) {
  const temps = data.map((d) => num(d.avg_temp_f)).filter((v) => v > 0);
  const med = median(temps);

  const warm = data.filter((d) => num(d.avg_temp_f) >= med);
  const cold = data.filter((d) => num(d.avg_temp_f) < med);

  const avg = (arr: ClimateCorrelation[], key: keyof ClimateCorrelation) => {
    const vals = arr.map((d) => num(d[key] as number | null | undefined)).filter((v) => v > 0);
    return vals.length > 0 ? vals.reduce((s, v) => s + v, 0) / vals.length : 0;
  };

  return [
    {
      metric: "Breweries / 100k",
      "Warm States": +avg(warm, "breweries_per_100k").toFixed(2),
      "Cold States": +avg(cold, "breweries_per_100k").toFixed(2),
    },
    {
      metric: "Econ Impact / Cap ($)",
      "Warm States": +avg(warm, "economic_impact_per_capita").toFixed(2),
      "Cold States": +avg(cold, "economic_impact_per_capita").toFixed(2),
    },
    {
      metric: "Production / Cap (bbl)",
      "Warm States": +avg(warm, "production_per_capita").toFixed(4),
      "Cold States": +avg(cold, "production_per_capita").toFixed(4),
    },
    {
      metric: "Gallons / 21+ Adult",
      "Warm States": +avg(warm, "gallons_per_21plus_adult").toFixed(1),
      "Cold States": +avg(cold, "gallons_per_21plus_adult").toFixed(1),
    },
  ];
}

function buildRadarData(data: ClimateCorrelation[]) {
  const top5 = [...data]
    .filter((d) => num(d.breweries_per_100k) > 0)
    .sort((a, b) => num(b.breweries_per_100k) - num(a.breweries_per_100k))
    .slice(0, 5);

  if (top5.length === 0) return { radarData: [], stateNames: [] };

  const fields = [
    { key: "avg_temp_f" as const, label: "Avg Temp" },
    { key: "annual_precip_inches" as const, label: "Precipitation" },
    { key: "breweries_per_100k" as const, label: "Brewery Density" },
    { key: "economic_impact_per_capita" as const, label: "Econ Impact/Cap" },
    { key: "production_per_capita" as const, label: "Production/Cap" },
  ];

  const allVals = data.filter((d) => num(d.breweries_per_100k) > 0);
  const ranges = fields.map((f) => {
    const vals = allVals.map((d) => num(d[f.key] as number | null | undefined));
    return { min: Math.min(...vals), max: Math.max(...vals) };
  });

  const radarData = fields.map((f, fi) => {
    const row: Record<string, string | number> = { dimension: f.label };
    top5.forEach((s) => {
      const name = s.state_name ?? s.state_key;
      row[name] = +normalize(num(s[f.key] as number | null | undefined), ranges[fi].min, ranges[fi].max).toFixed(1);
    });
    return row;
  });

  const stateNames = top5.map((s) => s.state_name ?? s.state_key);
  return { radarData, stateNames };
}

export function ClimateBeer() {
  const climate = useClimateCorrelation();
  const states = useStates();

  const isLoading = climate.isLoading || states.isLoading;
  const firstError = climate.error || states.error;

  const meanTemp = useMemo(() => {
    if (!climate.data) return 0;
    const temps = climate.data.map((d) => num(d.avg_temp_f)).filter((v) => v > 0);
    return temps.length > 0 ? temps.reduce((s, v) => s + v, 0) / temps.length : 0;
  }, [climate.data]);

  const comparisonData = useMemo(() => {
    if (!climate.data) return [];
    return buildComparisonData(climate.data);
  }, [climate.data]);

  const { radarData, stateNames } = useMemo(() => {
    if (!climate.data) return { radarData: [], stateNames: [] as string[] };
    return buildRadarData(climate.data);
  }, [climate.data]);

  const aiInsights = useMemo(() => {
    if (!states.data) return [];
    return states.data
      .filter((s) => s.ai_insight != null && s.ai_insight.trim() !== "")
      .slice(0, 5);
  }, [states.data]);

  if (isLoading) return <LoadingState />;
  if (firstError) {
    return (
      <ErrorState
        message={firstError.message}
        onRetry={() => { climate.refetch(); states.refetch(); }}
      />
    );
  }

  return (
    <>
      <Typography variant="h5" sx={{ mb: 0.5 }}>Climate &amp; Beer</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        Exploring how temperature and precipitation patterns correlate with brewery density,
        production, and economic impact across US states
      </Typography>

      {/* Scatter charts row */}
      <Grid container spacing={3} sx={{ mb: 3 }}>
        <Grid item xs={12} md={6}>
          <ChartCard
            title="Average Temperature vs Brewery Density"
            subtitle="Does warmer weather mean more breweries?"
          >
            <ResponsiveContainer width="100%" height={400}>
              <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis
                  type="number"
                  dataKey="avg_temp_f"
                  name="Avg Temperature (F)"
                  tick={{ fontSize: 12 }}
                  label={{ value: "Avg Temperature (\u00B0F)", position: "insideBottom", offset: -4, fontSize: 12 }}
                />
                <YAxis
                  type="number"
                  dataKey="breweries_per_100k"
                  name="Breweries per 100k"
                  tick={{ fontSize: 12 }}
                  label={{ value: "Breweries per 100k", angle: -90, position: "insideLeft", fontSize: 12 }}
                />
                <Tooltip content={<TempDensityTooltip />} />
                <ReferenceLine
                  x={meanTemp}
                  stroke="#94A3B8"
                  strokeDasharray="5 5"
                  label={{ value: `Mean ${fmtDec(meanTemp)}\u00B0F`, position: "top", fontSize: 11, fill: "#64748B" }}
                />
                <Scatter data={climate.data} fill="#B45309" opacity={0.8} />
              </ScatterChart>
            </ResponsiveContainer>
          </ChartCard>
        </Grid>

        <Grid item xs={12} md={6}>
          <ChartCard
            title="Annual Precipitation vs Production per Capita"
            subtitle="Water access and brewing capacity"
          >
            <ResponsiveContainer width="100%" height={400}>
              <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis
                  type="number"
                  dataKey="annual_precip_inches"
                  name="Annual Precipitation (in)"
                  tick={{ fontSize: 12 }}
                  label={{ value: "Annual Precipitation (in)", position: "insideBottom", offset: -4, fontSize: 12 }}
                />
                <YAxis
                  type="number"
                  dataKey="production_per_capita"
                  name="Production per Capita (bbl)"
                  tick={{ fontSize: 12 }}
                  label={{ value: "Production per Capita (bbl)", angle: -90, position: "insideLeft", fontSize: 12 }}
                />
                <Tooltip content={<PrecipProdTooltip />} />
                <Scatter data={climate.data} fill="#0B5FAE" opacity={0.8} />
              </ScatterChart>
            </ResponsiveContainer>
          </ChartCard>
        </Grid>
      </Grid>

      {/* Warm vs Cold comparison */}
      <Box sx={{ mb: 3 }}>
        <ChartCard
          title="Hot vs Cold States: Beer Metrics Comparison"
          subtitle="States split at median average temperature"
        >
          <ResponsiveContainer width="100%" height={350}>
            <BarChart data={comparisonData} margin={{ top: 10, right: 30, bottom: 10, left: 10 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip formatter={(v: number) => fmtDec(v, 2)} />
              <Legend />
              <Bar dataKey="Warm States" fill="#D97706" />
              <Bar dataKey="Cold States" fill="#0B5FAE" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </Box>

      {/* Radar chart */}
      {radarData.length > 0 && (
        <Box sx={{ mb: 3 }}>
          <ChartCard
            title="Top Beer States — Climate Profile"
            subtitle="Top 5 states by brewery density, dimensions normalized 0–100"
          >
            <ResponsiveContainer width="100%" height={400}>
              <RadarChart data={radarData}>
                <PolarGrid />
                <PolarAngleAxis dataKey="dimension" tick={{ fontSize: 12 }} />
                <PolarRadiusAxis angle={90} domain={[0, 100]} tick={{ fontSize: 10 }} />
                {stateNames.map((name, i) => (
                  <Radar
                    key={name}
                    name={name}
                    dataKey={name}
                    stroke={RADAR_COLORS[i % RADAR_COLORS.length]}
                    fill={RADAR_COLORS[i % RADAR_COLORS.length]}
                    fillOpacity={0.1}
                    strokeWidth={2}
                  />
                ))}
                <Legend />
                <Tooltip formatter={(v: number) => fmtDec(v, 1)} />
              </RadarChart>
            </ResponsiveContainer>
          </ChartCard>
        </Box>
      )}

      {/* AI Insights */}
      {aiInsights.length > 0 && (
        <Box sx={{ mb: 3 }}>
          <Typography variant="h6" sx={{ mb: 1.5 }}>AI Insights</Typography>
          <Paper variant="outlined" sx={{ p: 2.5 }}>
            <Stack spacing={1.5}>
              {aiInsights.map((s) => (
                <Typography key={s.state_key} variant="body2">
                  <Box component="span" sx={{ fontWeight: 700 }}>{s.state_name ?? s.state_key}:</Box>{" "}
                  {s.ai_insight}
                </Typography>
              ))}
            </Stack>
          </Paper>
        </Box>
      )}
    </>
  );
}
