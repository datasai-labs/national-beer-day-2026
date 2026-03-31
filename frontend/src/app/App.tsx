import React from "react";
import DashboardIcon from "@mui/icons-material/Dashboard";
import ExploreIcon from "@mui/icons-material/Explore";
import LocalBarIcon from "@mui/icons-material/LocalBar";
import TrendingUpIcon from "@mui/icons-material/TrendingUp";
import ThermostatIcon from "@mui/icons-material/Thermostat";
import {
  AppBar, Box, Drawer, List, ListItemButton, ListItemIcon, ListItemText,
  Toolbar, Typography,
} from "@mui/material";
import { Outlet, useLocation, useNavigate } from "react-router-dom";

const drawerWidth = 240;

const NAV = [
  { label: "Overview", path: "/", icon: <DashboardIcon /> },
  { label: "State Explorer", path: "/states", icon: <ExploreIcon /> },
  { label: "Brewery Landscape", path: "/breweries", icon: <LocalBarIcon /> },
  { label: "Production Trends", path: "/trends", icon: <TrendingUpIcon /> },
  { label: "Climate & Beer", path: "/climate", icon: <ThermostatIcon /> },
];

export function App() {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <Box sx={{ display: "flex", minHeight: "100vh", bgcolor: "background.default" }}>
      <AppBar position="fixed" sx={{ zIndex: (t) => t.zIndex.drawer + 1 }} color="transparent" elevation={0}>
        <Toolbar sx={{ borderBottom: 1, borderColor: "divider", backdropFilter: "blur(8px)", bgcolor: "rgba(255,255,255,0.85)" }}>
          <Typography variant="h6" sx={{ fontWeight: 800, color: "primary.main" }}>
            National Beer Day Analytics
          </Typography>
        </Toolbar>
      </AppBar>
      <Drawer
        variant="permanent"
        sx={{ width: drawerWidth, flexShrink: 0, "& .MuiDrawer-paper": { width: drawerWidth, boxSizing: "border-box" } }}
      >
        <Toolbar />
        <List sx={{ px: 1 }}>
          {NAV.map((n) => (
            <ListItemButton
              key={n.path}
              selected={location.pathname === n.path}
              onClick={() => navigate(n.path)}
              sx={{ borderRadius: 2, mb: 0.5 }}
            >
              <ListItemIcon>{n.icon}</ListItemIcon>
              <ListItemText primary={n.label} />
            </ListItemButton>
          ))}
        </List>
      </Drawer>
      <Box component="main" sx={{ flexGrow: 1, p: 3 }}>
        <Toolbar />
        <Outlet />
      </Box>
    </Box>
  );
}
