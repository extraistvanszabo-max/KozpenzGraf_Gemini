/**
 * FilterPanel komponens — gráf szűrők
 *
 * Szűrők:
 * - Időszak szűrő (date range picker)
 * - Értéksáv (min-max slider)
 * - CPV kód szűrő
 *
 * Megjegyzés: Az API integráció MVP-1-ben lesz bekötve.
 * Jelenleg csak a state-et kezeli.
 */

import { useState } from "react";
import type { FilterState } from "@/types/graph";

interface FilterPanelProps {
  filters: FilterState;
  onChange: (filters: FilterState) => void;
}

/** Összeg formázás slider felirathoz */
function formatSliderValue(value: number): string {
  if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(0)} Mrd`;
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(0)} M`;
  return `${value.toLocaleString("hu-HU")}`;
}

// Slider lépések (logaritmikus skála)
const SLIDER_VALUES = [
  0, 1_000_000, 5_000_000, 10_000_000, 50_000_000, 100_000_000, 500_000_000,
  1_000_000_000, 10_000_000_000,
];

export function FilterPanel({ filters, onChange }: FilterPanelProps) {
  const [isExpanded, setIsExpanded] = useState(true);

  const handleDateFromChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const date = e.target.value ? new Date(e.target.value) : undefined;
    onChange({ ...filters, dateFrom: date });
  };

  const handleDateToChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const date = e.target.value ? new Date(e.target.value) : undefined;
    onChange({ ...filters, dateTo: date });
  };

  const handleMinValueChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const index = parseInt(e.target.value);
    onChange({ ...filters, minValue: SLIDER_VALUES[index] });
  };

  const handleMaxValueChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const index = parseInt(e.target.value);
    onChange({ ...filters, maxValue: SLIDER_VALUES[index] });
  };

  const handleCpvChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    onChange({ ...filters, cpvCode: e.target.value || undefined });
  };

  const handleReset = () => {
    onChange({
      nodeTypes: ["company", "institution", "person", "tender", "contract"],
    });
  };

  const minValueIndex = filters.minValue
    ? SLIDER_VALUES.findIndex((v) => v >= (filters.minValue ?? 0))
    : 0;
  const maxValueIndex = filters.maxValue
    ? SLIDER_VALUES.findIndex((v) => v >= (filters.maxValue ?? Infinity))
    : SLIDER_VALUES.length - 1;

  const hasActiveFilters =
    filters.dateFrom ||
    filters.dateTo ||
    filters.minValue ||
    filters.maxValue ||
    filters.cpvCode;

  return (
    <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
      {/* Header */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between px-4 py-2.5 hover:bg-slate-50 transition-colors"
      >
        <div className="flex items-center gap-2">
          <svg
            className="w-4 h-4 text-slate-500"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707V17l-4 4v-6.586a1 1 0 00-.293-.707L3.293 7.293A1 1 0 013 6.586V4z"
            />
          </svg>
          <span className="text-sm font-medium text-slate-700">Szűrők</span>
          {hasActiveFilters && (
            <span className="inline-flex items-center px-1.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-700">
              Aktív
            </span>
          )}
        </div>
        <svg
          className={`w-4 h-4 text-slate-400 transition-transform ${isExpanded ? "rotate-180" : ""}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M19 9l-7 7-7-7"
          />
        </svg>
      </button>

      {/* Szűrő panel tartalom */}
      {isExpanded && (
        <div className="px-4 pb-4 border-t border-slate-100 space-y-4 pt-3">
          {/* Időszak szűrő */}
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1.5">
              Időszak
            </label>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <input
                  type="date"
                  value={filters.dateFrom?.toISOString().split("T")[0] ?? ""}
                  onChange={handleDateFromChange}
                  className="w-full text-xs border border-slate-300 rounded px-2 py-1.5 focus:outline-none focus:ring-1 focus:ring-blue-500"
                  placeholder="2020-01-01"
                />
                <span className="text-xs text-slate-400 mt-0.5 block">-tól</span>
              </div>
              <div>
                <input
                  type="date"
                  value={filters.dateTo?.toISOString().split("T")[0] ?? ""}
                  onChange={handleDateToChange}
                  className="w-full text-xs border border-slate-300 rounded px-2 py-1.5 focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
                <span className="text-xs text-slate-400 mt-0.5 block">-ig</span>
              </div>
            </div>
          </div>

          {/* Értéksáv slider */}
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1.5">
              Szerződéses érték
            </label>
            <div className="space-y-2">
              <div>
                <div className="flex justify-between text-xs text-slate-500 mb-1">
                  <span>Min</span>
                  <span className="font-medium">
                    {filters.minValue ? formatSliderValue(filters.minValue) : "—"} Ft
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={SLIDER_VALUES.length - 1}
                  value={minValueIndex}
                  onChange={handleMinValueChange}
                  className="w-full h-1.5 bg-slate-200 rounded appearance-none cursor-pointer accent-blue-600"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs text-slate-500 mb-1">
                  <span>Max</span>
                  <span className="font-medium">
                    {filters.maxValue ? formatSliderValue(filters.maxValue) : "—"} Ft
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={SLIDER_VALUES.length - 1}
                  value={maxValueIndex}
                  onChange={handleMaxValueChange}
                  className="w-full h-1.5 bg-slate-200 rounded appearance-none cursor-pointer accent-blue-600"
                />
              </div>
            </div>
          </div>

          {/* CPV kód szűrő */}
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1.5">
              CPV kód
            </label>
            <input
              type="text"
              value={filters.cpvCode ?? ""}
              onChange={handleCpvChange}
              placeholder="pl. 45000000"
              className="w-full text-xs border border-slate-300 rounded px-2 py-1.5 focus:outline-none focus:ring-1 focus:ring-blue-500 font-mono"
              maxLength={11}
            />
            <p className="text-xs text-slate-400 mt-0.5">
              Formátum: 8 számjegy (pl. 45000000)
            </p>
          </div>

          {/* Szűrők törlése */}
          {hasActiveFilters && (
            <button
              onClick={handleReset}
              className="w-full text-xs text-slate-500 hover:text-slate-700 underline text-left"
            >
              Szűrők törlése
            </button>
          )}

          {/* API integráció jelzése */}
          <p className="text-xs text-slate-400 italic">
            API integráció: MVP-1
          </p>
        </div>
      )}
    </div>
  );
}
