/**
 * useGraphData hook — gráf adatok betöltése és state kezelése
 *
 * A /api/v1/graph/neighbors végpontot hívja és kezeli a loading/error állapotokat.
 */

import { useState, useCallback } from "react";
import { fetchGraphNeighbors } from "@/api/client";
import type { GraphDataState, GraphResponse } from "@/types/graph";

interface UseGraphDataReturn {
  graphData: GraphResponse | null;
  isLoading: boolean;
  error: string | null;
  loadNeighbors: (
    nodeId: string,
    nodeType?: string,
    depth?: number
  ) => Promise<void>;
  reset: () => void;
}

/**
 * Gráf szomszédsági adatok betöltése.
 *
 * Használat:
 * ```tsx
 * const { graphData, isLoading, error, loadNeighbors } = useGraphData();
 *
 * // Node kattintásra
 * await loadNeighbors(nodeId, 'company', 1);
 * ```
 */
export function useGraphData(): UseGraphDataReturn {
  const [state, setState] = useState<GraphDataState>({
    data: null,
    isLoading: false,
    error: null,
  });

  const loadNeighbors = useCallback(
    async (
      nodeId: string,
      nodeType: string = "company",
      depth: number = 1
    ): Promise<void> => {
      setState((prev) => ({ ...prev, isLoading: true, error: null }));

      try {
        const data = await fetchGraphNeighbors(nodeId, {
          node_type: nodeType,
          depth,
        });
        setState({ data, isLoading: false, error: null });
      } catch (err) {
        const errorMessage =
          err instanceof Error ? err.message : "Gráf adatok betöltése sikertelen";
        setState((prev) => ({
          ...prev,
          isLoading: false,
          error: errorMessage,
        }));
      }
    },
    []
  );

  const reset = useCallback(() => {
    setState({ data: null, isLoading: false, error: null });
  }, []);

  return {
    graphData: state.data,
    isLoading: state.isLoading,
    error: state.error,
    loadNeighbors,
    reset,
  };
}
