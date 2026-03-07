/**
 * App — KözpénzGráf főalkalmazás
 *
 * Layout:
 * - Felső sáv: keresőmező + szűrők
 * - Bal oldal (70%): interaktív Cytoscape.js gráf
 * - Jobb oldal (30%): kijelölt node részletei
 */

import { useState, useCallback } from "react";
import { GraphView } from "@/components/GraphView";
import { NodeDetail } from "@/components/NodeDetail";
import { SearchBar } from "@/components/SearchBar";
import { FilterPanel } from "@/components/FilterPanel";
import { useGraphData } from "@/hooks/useGraphData";
import { fetchEntityProfile } from "@/api/client";
import type { EntityProfile, FilterState, NodeType, SelectedNode } from "@/types/graph";

export default function App() {
  const { graphData, isLoading: isGraphLoading, error: graphError, loadNeighbors } =
    useGraphData();

  const [selectedNode, setSelectedNode] = useState<SelectedNode | null>(null);
  const [filters, setFilters] = useState<FilterState>({
    nodeTypes: ["company", "institution", "person", "tender", "contract"],
  });

  /** Node kijelölés kezelése — gráfból jövő kattintás */
  const handleNodeSelect = useCallback(
    async (nodeId: string, nodeType: NodeType) => {
      setSelectedNode({
        id: nodeId,
        type: nodeType,
        profile: null,
        isLoadingProfile: true,
      });

      try {
        const profile = await fetchEntityProfile(nodeType, nodeId);
        setSelectedNode((prev) =>
          prev?.id === nodeId ? { ...prev, profile, isLoadingProfile: false } : prev
        );

        // A kijelölt node szomszédait is betöltjük
        await loadNeighbors(nodeId, nodeType, 1);
      } catch (err) {
        console.error("Profil betöltési hiba:", err);
        setSelectedNode((prev) =>
          prev?.id === nodeId ? { ...prev, isLoadingProfile: false } : prev
        );
      }
    },
    [loadNeighbors]
  );

  /** Keresési találat kijelölése */
  const handleSearchSelect = useCallback(
    (nodeId: string, nodeType: NodeType) => {
      handleNodeSelect(nodeId, nodeType);
    },
    [handleNodeSelect]
  );

  const handlePanelClose = useCallback(() => {
    setSelectedNode(null);
  }, []);

  return (
    <div className="h-screen flex flex-col bg-slate-100">
      {/* Fejléc */}
      <header className="bg-white border-b border-slate-200 px-4 py-3 flex items-center gap-4 shadow-sm">
        {/* Logo */}
        <div className="flex items-center gap-2 shrink-0">
          <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
            <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M13 10V3L4 14h7v7l9-11h-7z"
              />
            </svg>
          </div>
          <div>
            <h1 className="text-sm font-bold text-slate-900 leading-none">KözpénzGráf</h1>
            <p className="text-xs text-slate-500">közpénz-átláthatóság</p>
          </div>
        </div>

        {/* Keresőmező */}
        <SearchBar onSelect={handleSearchSelect} />

        {/* Jobb oldali eszközök */}
        <div className="flex items-center gap-2 ml-auto">
          <a
            href="/docs"
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-slate-500 hover:text-slate-700"
          >
            API docs
          </a>
          <span className="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded-full font-medium">
            MVP-0
          </span>
        </div>
      </header>

      {/* Fő tartalom */}
      <div className="flex-1 flex overflow-hidden">
        {/* Bal oldali panel: szűrők */}
        <aside className="w-56 shrink-0 bg-white border-r border-slate-200 p-3 overflow-y-auto">
          <FilterPanel filters={filters} onChange={setFilters} />
        </aside>

        {/* Gráf nézet (70%-os arány a szűrő panel nélküli területből) */}
        <main className="flex-1 flex overflow-hidden">
          {/* Gráf */}
          <div
            className={`flex-1 relative overflow-hidden ${
              selectedNode ? "w-[70%]" : "w-full"
            }`}
          >
            {/* Hibaüzenet */}
            {graphError && (
              <div className="absolute top-4 left-1/2 -translate-x-1/2 z-20 bg-red-50 border border-red-200 rounded-lg px-4 py-2 text-sm text-red-700 shadow-sm max-w-md">
                <span className="font-medium">Hiba:</span> {graphError}
              </div>
            )}

            <GraphView
              data={graphData}
              onNodeSelect={handleNodeSelect}
              isLoading={isGraphLoading}
            />
          </div>

          {/* Jobb oldali panel: node részletek (30%) */}
          {selectedNode && (
            <aside className="w-72 shrink-0 bg-white border-l border-slate-200 overflow-hidden">
              <NodeDetail
                nodeId={selectedNode.id}
                nodeType={selectedNode.type}
                profile={selectedNode.profile}
                isLoading={selectedNode.isLoadingProfile}
                onClose={handlePanelClose}
              />
            </aside>
          )}
        </main>
      </div>

      {/* Állapotsor */}
      <footer className="bg-white border-t border-slate-200 px-4 py-1.5 flex items-center gap-4 text-xs text-slate-500">
        <span>
          {graphData
            ? `${graphData.total_nodes} node, ${graphData.total_edges} él betöltve`
            : "Nincs betöltött adat"}
        </span>
        {isGraphLoading && (
          <span className="flex items-center gap-1 text-blue-600">
            <span className="inline-block w-2 h-2 rounded-full bg-blue-600 animate-pulse" />
            Betöltés...
          </span>
        )}
        <span className="ml-auto">KözpénzGráf v0.1.0 · MIT</span>
      </footer>
    </div>
  );
}
