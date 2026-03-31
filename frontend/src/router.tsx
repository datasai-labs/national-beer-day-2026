import React, { Suspense, lazy } from "react";
import { createBrowserRouter, Navigate } from "react-router-dom";

import { App } from "./app/App";
import { LoadingState } from "./components/States";

const Overview = lazy(() => import("./pages/Overview").then((m) => ({ default: m.Overview })));
const StateExplorer = lazy(() => import("./pages/StateExplorer").then((m) => ({ default: m.StateExplorer })));
const BreweryLandscape = lazy(() => import("./pages/BreweryLandscape").then((m) => ({ default: m.BreweryLandscape })));
const ProductionTrends = lazy(() => import("./pages/ProductionTrends").then((m) => ({ default: m.ProductionTrends })));
const ClimateBeer = lazy(() => import("./pages/ClimateBeer").then((m) => ({ default: m.ClimateBeer })));

function Lazy({ children }: { children: React.ReactNode }) {
  return <Suspense fallback={<LoadingState />}>{children}</Suspense>;
}

export const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <Lazy><Overview /></Lazy> },
      { path: "states", element: <Lazy><StateExplorer /></Lazy> },
      { path: "breweries", element: <Lazy><BreweryLandscape /></Lazy> },
      { path: "trends", element: <Lazy><ProductionTrends /></Lazy> },
      { path: "climate", element: <Lazy><ClimateBeer /></Lazy> },
      { path: "*", element: <Navigate to="/" replace /> },
    ],
  },
]);
