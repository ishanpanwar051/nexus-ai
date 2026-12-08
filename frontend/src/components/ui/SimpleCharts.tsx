"use client";

import React from "react";

interface DataPoint {
  label: string;
  value: number;
}

export function SimpleLineChart({
  data,
  color = "#1e1b4b",
  fill = "rgba(37, 99, 235, 0.08)",
  valueSuffix = "",
  emptyLabel = "No activity recorded yet.",
}: {
  data: DataPoint[];
  color?: string;
  fill?: string;
  valueSuffix?: string;
  emptyLabel?: string;
}) {
  if (!data || data.length === 0) {
    return (
      <div className="h-44 flex items-center justify-center text-xs text-slate-400 border border-dashed border-slate-200 rounded-lg">
        {emptyLabel}
      </div>
    );
  }

  const width = 420;
  const height = 150;
  const padX = 16;
  const padY = 18;
  const maxVal = Math.max(1, ...data.map((d) => d.value));

  const coords = data.map((d, idx) => {
    const x =
      data.length === 1
        ? width / 2
        : padX + (idx / (data.length - 1)) * (width - padX * 2);
    const y = height - padY - (d.value / maxVal) * (height - padY * 2);
    return { x, y, ...d };
  });

  const linePath = coords
    .map((p, i) => `${i === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(" ");
  const areaPath =
    coords.length > 1
      ? `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${height - padY} L ${coords[0].x.toFixed(1)} ${height - padY} Z`
      : "";

  return (
    <div className="space-y-2">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-36 overflow-visible">
        <line
          x1={padX}
          y1={height - padY}
          x2={width - padX}
          y2={height - padY}
          stroke="#e2e8f0"
          strokeWidth="1"
        />
        <line
          x1={padX}
          y1={height / 2}
          x2={width - padX}
          y2={height / 2}
          stroke="#f1f5f9"
          strokeDasharray="3 3"
          strokeWidth="1"
        />
        {areaPath && <path d={areaPath} fill={fill} />}
        {coords.length > 1 && (
          <path
            d={linePath}
            fill="none"
            stroke={color}
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        )}
        {coords.map((pt, idx) => (
          <g key={idx}>
            <circle cx={pt.x} cy={pt.y} r="3.5" fill="#ffffff" stroke={color} strokeWidth="2">
              <title>{`${pt.label}: ${pt.value}${valueSuffix}`}</title>
            </circle>
          </g>
        ))}
      </svg>
      <div className="flex items-center justify-between text-[11px] text-slate-500 px-2">
        {data.map((d, idx) => (
          <span key={idx} className="truncate max-w-[60px] text-center">
            {d.label}
          </span>
        ))}
      </div>
    </div>
  );
}

export function SimpleBarChart({
  data,
  barColor = "#2563eb",
  valueSuffix = "",
  emptyLabel = "No distribution data yet.",
}: {
  data: DataPoint[];
  barColor?: string;
  valueSuffix?: string;
  emptyLabel?: string;
}) {
  if (!data || data.length === 0) {
    return (
      <div className="h-44 flex items-center justify-center text-xs text-slate-400 border border-dashed border-slate-200 rounded-lg">
        {emptyLabel}
      </div>
    );
  }

  const maxVal = Math.max(1, ...data.map((d) => d.value));

  return (
    <div className="space-y-3">
      {data.map((item, idx) => {
        const pct = Math.min(100, Math.max(2, Math.round((item.value / maxVal) * 100)));
        return (
          <div key={idx} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-slate-700 truncate">{item.label}</span>
              <span className="font-mono text-slate-600 tabular-nums">
                {item.value}
                {valueSuffix}
              </span>
            </div>
            <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-300"
                style={{ width: `${pct}%`, backgroundColor: barColor }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
