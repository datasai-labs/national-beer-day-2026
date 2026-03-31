import React from "react";
import { Box } from "@mui/material";
import { DataGrid, GridColDef, GridToolbar } from "@mui/x-data-grid";

export function DataTable<T extends Record<string, unknown>>({
  rows, columns, getRowId, height = 560,
}: {
  rows: T[];
  columns: GridColDef[];
  getRowId: (row: T) => string;
  height?: number;
}) {
  return (
    <Box sx={{ height, width: "100%" }}>
      <DataGrid
        rows={rows}
        columns={columns}
        getRowId={getRowId}
        pageSizeOptions={[10, 25, 50]}
        initialState={{ pagination: { paginationModel: { pageSize: 25 } } }}
        slots={{ toolbar: GridToolbar }}
        slotProps={{ toolbar: { showQuickFilter: true } }}
        sx={{
          "& .MuiDataGrid-columnHeaders": { bgcolor: "action.hover" },
          "& .MuiDataGrid-row:hover": { bgcolor: "action.hover" },
          "& .MuiDataGrid-cell:focus": { outline: "none" },
        }}
      />
    </Box>
  );
}
