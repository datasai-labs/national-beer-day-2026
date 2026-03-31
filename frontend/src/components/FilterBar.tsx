import React from "react";
import { Box, Button, Stack } from "@mui/material";

export function FilterBar({ children, onReset }: { children: React.ReactNode; onReset?: () => void }) {
  return (
    <Box sx={{ mb: 2 }}>
      <Stack direction={{ xs: "column", md: "row" }} spacing={1.5} alignItems="center">
        <Box sx={{ flex: 1, width: "100%" }}>{children}</Box>
        {onReset ? <Button variant="text" onClick={onReset}>Reset</Button> : null}
      </Stack>
    </Box>
  );
}
