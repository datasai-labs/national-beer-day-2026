import { useMemo } from "react";
import { Box, Chip, Grid, Paper, Typography } from "@mui/material";
import {
  Treemap, PieChart, Pie, Cell, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from "recharts";

import { useBreweryTypesNational, useBreweryTypesByState, useStates } from "../api/hooks";
import { ChartCard } from "../components/charts/ChartCard";
import { LoadingState, ErrorState } from "../components/States";

const COLORS = ["#B45309", "#0B5FAE", "#16A34A", "#D97706", "#DC2626", "#7C3AED", "#0891B2", "#64748B"];

const TIER_COLORS: Record<string, string> = {
  "Elite Beer State": "#16A34A",
  "Strong Beer Culture": "#0B5FAE",
  "Growing Scene": "#D97706",
  "Emerging Market": "#B45309",
  "Developing": "#64748B",
};

function TreemapCell(props: any) {
  const { x, y, width, height, name, index, fill } = props;
  const bg = fill || COLORS[(index ?? 0) % COLORS.length];
  return (
    <g>
      <rect x={x} y={y} width={width} height={height} style={{ fill: bg, stroke: "#fff", strokeWidth: 2 }} />
      {width > 55 && height > 30 ? (
        <>
          <text
            x={x + width / 2}
            y={y + height / 2 - 7}
            textAnchor="middle"
            fill="#fff"
            fontSize={12}
            fontWeight={600}
          >
            {name}
          </text>
          <text
            x={x + width / 2}
            y={y + height / 2 + 10}
            textAnchor="middle"
            fill="rgba(255,255,255,0.85)"
            fontSize={11}
          >
            {(props.size ?? props.value)?.toLocaleString()}
          </text>
        </>
      ) : null}
    </g>
  );
}

export function BreweryLandscape() {
  const national = useBreweryTypesNational();
  const byState = useBreweryTypesByState();
  const statesQuery = useStates();

  const isLoading = national.isLoading || byState.isLoading || statesQuery.isLoading;
  const firstError = national.error || byState.error || statesQuery.error;

  const treemapData = useMemo(() => {
    if (!national.data) return [];
    return national.data.map((d) => ({ name: d.brewery_type, size: d.total_count }));
  }, [national.data]);

  const { stackedData, allTypes } = useMemo(() => {
    if (!byState.data) return { stackedData: [] as Record<string, any>[], allTypes: [] as string[] };

    const types = [...new Set(byState.data.map((d) => d.brewery_type))];
    const stateMap = new Map<string, Record<string, any>>();

    for (const row of byState.data) {
      const label = row.state_name ?? row.state_key;
      if (!stateMap.has(row.state_key)) {
        stateMap.set(row.state_key, { state_name: label, _total: 0 });
      }
      const entry = stateMap.get(row.state_key)!;
      entry[row.brewery_type] = row.count;
      entry._total += row.count;
    }

    const sorted = [...stateMap.values()]
      .sort((a, b) => b._total - a._total)
      .slice(0, 20);

    return { stackedData: sorted, allTypes: types };
  }, [byState.data]);

  const tierGroups = useMemo(() => {
    if (!statesQuery.data) return [];
    const groups = new Map<string, string[]>();
    for (const s of statesQuery.data) {
      const tier = s.beer_tier ?? "Unknown";
      if (!groups.has(tier)) groups.set(tier, []);
      groups.get(tier)!.push(s.state_name ?? s.state_key);
    }
    return [...groups.entries()]
      .map(([tier, names]) => ({ tier, states: names.sort() }))
      .sort((a, b) => b.states.length - a.states.length);
  }, [statesQuery.data]);

  if (isLoading) return <LoadingState />;
  if (firstError) {
    return (
      <ErrorState
        message={firstError.message}
        onRetry={() => { national.refetch(); byState.refetch(); statesQuery.refetch(); }}
      />
    );
  }

  return (
    <>
      <Typography variant="h5" sx={{ mb: 3 }}>Brewery Landscape</Typography>

      <Grid container spacing={3} sx={{ mb: 3 }}>
        <Grid item xs={12} md={6}>
          <ChartCard title="National Brewery Type Distribution">
            <ResponsiveContainer width="100%" height={300}>
              <Treemap data={treemapData} dataKey="size" content={<TreemapCell />}>
                {treemapData.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Treemap>
            </ResponsiveContainer>
          </ChartCard>
        </Grid>
        <Grid item xs={12} md={6}>
          <ChartCard title="Type Breakdown">
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={national.data}
                  dataKey="count"
                  nameKey="brewery_type"
                  cx="50%"
                  cy="50%"
                  outerRadius={100}
                  label={({ brewery_type, pct }: any) =>
                    `${brewery_type} (${pct != null ? pct.toFixed(1) : "?"}%)`
                  }
                >
                  {national.data?.map((_, idx) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v: number) => v.toLocaleString()} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </ChartCard>
        </Grid>
      </Grid>

      <Box sx={{ mb: 3 }}>
        <ChartCard title="Top 20 States — Type Distribution">
          <ResponsiveContainer width="100%" height={400}>
            <BarChart data={stackedData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="state_name" tick={{ fontSize: 11 }} angle={-35} textAnchor="end" height={60} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Legend />
              {allTypes.map((type, i) => (
                <Bar key={type} dataKey={type} stackId="types" fill={COLORS[i % COLORS.length]} name={type} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </Box>

      <Typography variant="h6" sx={{ mb: 2 }}>AI Beer Tier Classifications</Typography>
      <Grid container spacing={2}>
        {tierGroups.map(({ tier, states: stateNames }) => (
          <Grid item xs={12} md={6} lg={4} key={tier}>
            <Paper variant="outlined" sx={{ p: 2 }}>
              <Chip
                label={`${tier} (${stateNames.length})`}
                size="small"
                sx={{
                  mb: 1,
                  fontWeight: 600,
                  bgcolor: TIER_COLORS[tier] ?? "#64748B",
                  color: "#fff",
                }}
              />
              <Typography variant="body2" color="text.secondary">
                {stateNames.join(", ")}
              </Typography>
            </Paper>
          </Grid>
        ))}
      </Grid>
    </>
  );
}
