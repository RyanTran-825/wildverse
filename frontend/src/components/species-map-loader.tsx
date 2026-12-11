"use client";

// next/dynamic + ssr:false: chỉ tải MapLibre trong trình duyệt, không render trên server.
import dynamic from "next/dynamic";

import type { MapLabels } from "./species-map";

const SpeciesMap = dynamic(() => import("./species-map"), {
  ssr: false,
  loading: () => <div className="h-full min-h-[380px] w-full animate-pulse rounded-2xl bg-forest-100" />,
});

export function SpeciesMapLoader(props: {
  gbifTaxonKey: number;
  locale: "vi" | "en";
  labels: MapLabels;
  height?: string;
  zoom?: number;
}) {
  return <SpeciesMap {...props} />;
}
