import { useMemo } from "react";
import { Grid, Typography } from "@mui/material";
import { GridColDef } from "@mui/x-data-grid";
import {
  ScatterChart, Scatter, XAxis, YAxis, ZAxis,
  CartesianGrid, Tooltip, ResponsiveContainer,
} from "recharts";

import { useStates } from "../api/hooks";
import type { StateSummary } from "../api/types";
import { ChartCard } from "../components/charts/ChartCard";
import { DataTable } from "../components/DataTable";
import { LoadingState, ErrorState } from "../components/States";

function ScatterTooltip({ active, payload }: { active?: boolean; payload?: Array<{ payload: StateSummary }> }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div style={{ background: "#fff", border: "1px solid #ddd", borderRadius: 6, padding: "8px 12px", fontSize: 13 }}>
      <strong>{d.state_name ?? d.state_key}</strong>
      <div>Population: {d.population_total?.toLocaleString() ?? "--"}</div>
      <div>Breweries: {d.brewery_count.toLocaleString()}</div>
      <div>Impact: {d.economic_impact_million_usd != null ? `$${d.economic_impact_million_usd.toLocaleString()}M` : "--"}</div>
    </div>
  );
}

const columns: GridColDef[] = [
  { field: "state_name", headerName: "State Name", flex: 1, minWidth: 150 },
  {
    field: "brewery_count", headerName: "Brewery Count", width: 130, type: "number",
    valueFormatter: (value: number | null) => value != null ? value.toLocaleString() : "--",
  },
  {
    field: "breweries_per_100k", headerName: "Breweries per 100k", width: 160, type: "number",
    valueFormatter: (value: number | null) => value != null ? value.toFixed(1) : "--",
  },
  {
    field: "economic_impact_million_usd", headerName: "Economic Impact ($M)", width: 180, type: "number",
    valueFormatter: (value: number | null) => value != null ? `$${value.toLocaleString()}` : "--",
  },
  {
    field: "production_barrels", headerName: "Production (barrels)", width: 170, type: "number",
    valueFormatter: (value: number | null) => value != null ? value.toLocaleString() : "--",
  },
  {
    field: "population_total", headerName: "Population", width: 140, type: "number",
    valueFormatter: (value: number | null) => value != null ? value.toLocaleString() : "--",
  },
  {
    field: "avg_temp_f", headerName: "Avg Temp (F)", width: 120, type: "number",
    valueFormatter: (value: number | null) => value != null ? value.toFixed(1) : "--",
  },
  { field: "beer_tier", headerName: "Beer Tier", width: 120 },
];

export function StateExplorer() {
  const states = useStates();

  const sorted = useMemo(
    () => [...(states.data ?? [])].sort((a, b) => b.brewery_count - a.brewery_count),
    [states.data],
  );

  if (states.isLoading) return <LoadingState />;
  if (states.isError) return <ErrorState message={states.error?.message} onRetry={() => states.refetch()} />;

  return (
    <>
      <Typography variant="h5" sx={{ mb: 3 }}>State Explorer</Typography>

      <Grid container spacing={3} sx={{ mb: 3 }}>
        <Grid item xs={12}>
          <ChartCard title="Population vs Brewery Count" subtitle="Bubble size reflects economic impact">
            <ResponsiveContainer width="100%" height={400}>
              <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis
                  dataKey="population_total"
                  type="number"
                  name="Population"
                  tickFormatter={(v: number) => `${(v / 1_000_000).toFixed(1)}m`}
                />
                <YAxis dataKey="brewery_count" type="number" name="Brewery Count" />
                <ZAxis dataKey="economic_impact_million_usd" range={[40, 400]} name="Economic Impact ($M)" />
                <Tooltip content={<ScatterTooltip />} />
                <Scatter data={sorted} fill="#B45309" />
              </ScatterChart>
            </ResponsiveContainer>
          </ChartCard>
        </Grid>
      </Grid>

      <DataTable
        rows={sorted}
        columns={columns}
        getRowId={(r: StateSummary) => r.state_key}
      />
    </>
  );
}
