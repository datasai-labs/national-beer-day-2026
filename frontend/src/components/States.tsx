import React from "react";
import { Alert, Box, Button, CircularProgress, Stack, Typography } from "@mui/material";

export function LoadingState({ message = "Loading..." }: { message?: string }) {
  return (
    <Box sx={{ p: 4, display: "flex", justifyContent: "center" }}>
      <Stack alignItems="center" spacing={1}>
        <CircularProgress size={28} />
        <Typography variant="body2" color="text.secondary">{message}</Typography>
      </Stack>
    </Box>
  );
}

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  return (
    <Alert
      severity="error"
      action={onRetry ? <Button size="small" color="inherit" onClick={onRetry}>Retry</Button> : undefined}
    >
      {message ?? "Something went wrong"}
    </Alert>
  );
}

export function EmptyState({ title, description }: { title: string; description?: string }) {
  return (
    <Box sx={{ p: 4, textAlign: "center" }}>
      <Typography variant="h6" color="text.secondary">{title}</Typography>
      {description ? <Typography variant="body2" color="text.secondary">{description}</Typography> : null}
    </Box>
  );
}
