/**
 * GraphView komponens — Cytoscape.js alapú interaktív gráf megjelenítő
 *
 * Funkciók:
 * - Node mérete az összeg alapján skálázódik (log skála)
 * - Node színe a kockázati pontszám alapján: zöld/sárga/piros
 * - Élek vastagsága a pénzáramlás nagysága alapján
 * - Kattintásra NodeDetail panel jelenik meg
 * - Zoom, pan, tooltip (mouseover) támogatott
 */

import { useRef, useCallback } from "react";
import CytoscapeComponent from "react-cytoscapejs";
import type cytoscape from "cytoscape";
import type { GraphResponse, NodeType } from "@/types/graph";

interface GraphViewProps {
  data: GraphResponse | null;
  onNodeSelect: (nodeId: string, nodeType: NodeType) => void;
  isLoading: boolean;
}

// ---------------------------------------------------------------------------
// Stílusok
// ---------------------------------------------------------------------------

/** Node szín a kockázati pontszám alapján */
function getRiskColor(riskScore?: number): string {
  if (riskScore === undefined || riskScore === null) return "#6b7280"; // szürke — ismeretlen
  if (riskScore < 0.33) return "#22c55e"; // zöld — alacsony kockázat
  if (riskScore < 0.66) return "#f59e0b"; // sárga — közepes kockázat
  return "#ef4444"; // piros — magas kockázat
}

/** Node méret a pénzügyi összeg alapján (log skálán, 20–80px között) */
function getNodeSize(totalValue?: number): number {
  if (!totalValue || totalValue <= 0) return 30;
  const logVal = Math.log10(Math.max(totalValue, 1_000_000));
  // 6 = 1M Ft → 20px, 12 = 1T Ft → 80px (lineáris interpoláció)
  return Math.min(80, Math.max(20, ((logVal - 6) / 6) * 60 + 20));
}

/** Él vastagság az összeg alapján (1–10px) */
function getEdgeWidth(amount?: number): number {
  if (!amount || amount <= 0) return 1;
  const logVal = Math.log10(Math.max(amount, 1_000_000));
  return Math.min(10, Math.max(1, (logVal - 6) / 6 * 9 + 1));
}

/** Node ikon típusonként */
const NODE_TYPE_LABELS: Record<string, string> = {
  company: "Cég",
  institution: "Intézmény",
  person: "Személy",
  tender: "Tender",
  contract: "Szerződés",
};

// ---------------------------------------------------------------------------
// Cytoscape stíluslap
// ---------------------------------------------------------------------------

const CYTOSCAPE_STYLESHEET: cytoscape.Stylesheet[] = [
  {
    selector: "node",
    style: {
      label: "data(label)",
      "text-valign": "bottom" as const,
      "text-halign": "center" as const,
      "font-size": 11,
      "text-max-width": 120,
      "text-wrap": "ellipsis" as const,
      "background-color": (ele: cytoscape.NodeSingular) =>
        getRiskColor(ele.data("risk_score") as number | undefined),
      width: (ele: cytoscape.NodeSingular) =>
        getNodeSize(ele.data("total_value") as number | undefined),
      height: (ele: cytoscape.NodeSingular) =>
        getNodeSize(ele.data("total_value") as number | undefined),
      "border-width": 2,
      "border-color": "#1e293b",
      color: "#1e293b",
      "overlay-padding": 8,
      "z-index": 10,
    },
  },
  {
    selector: "node:selected",
    style: {
      "border-width": 4,
      "border-color": "#3b82f6",
      "background-color": "#93c5fd",
    },
  },
  {
    selector: "node:hover",
    style: {
      "border-width": 3,
      "border-color": "#60a5fa",
      cursor: "pointer",
    },
  },
  {
    selector: 'node[node_type = "institution"]',
    style: {
      shape: "rectangle" as const,
    },
  },
  {
    selector: 'node[node_type = "person"]',
    style: {
      shape: "ellipse" as const,
    },
  },
  {
    selector: 'node[node_type = "tender"]',
    style: {
      shape: "diamond" as const,
    },
  },
  {
    selector: "edge",
    style: {
      width: (ele: cytoscape.EdgeSingular) =>
        getEdgeWidth(ele.data("amount") as number | undefined),
      "line-color": "#94a3b8",
      "target-arrow-color": "#94a3b8",
      "target-arrow-shape": "triangle" as const,
      "curve-style": "bezier" as const,
      label: "data(label)",
      "font-size": 9,
      "text-background-color": "#ffffff",
      "text-background-opacity": 0.8,
      "text-background-padding": "2px" as unknown as number,
    },
  },
  {
    selector: 'edge[edge_type = "owns"]',
    style: {
      "line-color": "#a78bfa",
      "target-arrow-color": "#a78bfa",
      "line-style": "dashed" as const,
    },
  },
  {
    selector: 'edge[edge_type = "subcontracts"]',
    style: {
      "line-color": "#fb923c",
      "target-arrow-color": "#fb923c",
    },
  },
  {
    selector: "edge:selected",
    style: {
      "line-color": "#3b82f6",
      "target-arrow-color": "#3b82f6",
      width: 3,
    },
  },
];

// ---------------------------------------------------------------------------
// Komponens
// ---------------------------------------------------------------------------

export function GraphView({ data, onNodeSelect, isLoading }: GraphViewProps) {
  const cyRef = useRef<cytoscape.Core | null>(null);

  /** Cytoscape.js elemek összeállítása a gráf adatból */
  const elements: cytoscape.ElementDefinition[] = data
    ? [
        ...data.nodes.map((node) => ({
          data: {
            id: node.data.id,
            label: node.data.label,
            node_type: node.data.node_type,
            total_value: node.data.total_value,
            risk_score: node.data.risk_score,
            ...node.data.meta,
          },
          group: "nodes" as const,
        })),
        ...data.edges.map((edge) => ({
          data: {
            id: edge.data.id,
            source: edge.data.source,
            target: edge.data.target,
            edge_type: edge.data.edge_type,
            amount: edge.data.amount,
            label: edge.data.label,
            ...edge.data.meta,
          },
          group: "edges" as const,
        })),
      ]
    : [];

  const handleCyInit = useCallback(
    (cy: cytoscape.Core) => {
      cyRef.current = cy;

      // Node kattintás eseménykezelő
      cy.on("tap", "node", (evt) => {
        const node = evt.target;
        const nodeId = node.data("id") as string;
        const nodeType = node.data("node_type") as NodeType;
        onNodeSelect(nodeId, nodeType);
      });

      // Tooltip megjelenítése mouseover-re
      cy.on("mouseover", "node", (evt) => {
        const node = evt.target;
        const label = node.data("label") as string;
        const nodeType = node.data("node_type") as string;
        const value = node.data("total_value") as number | undefined;

        let tooltipText = `${NODE_TYPE_LABELS[nodeType] || nodeType}: ${label}`;
        if (value) {
          tooltipText += `\nÖsszeg: ${value.toLocaleString("hu-HU")} Ft`;
        }

        // Egyszerű title tooltip
        node.style("label", tooltipText.split("\n")[0]);
      });

      cy.on("mouseout", "node", (evt) => {
        const node = evt.target;
        node.style("label", node.data("label") as string);
      });
    },
    [onNodeSelect]
  );

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full bg-slate-50">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4" />
          <p className="text-slate-600">Gráf adatok betöltése...</p>
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex items-center justify-center h-full bg-slate-50">
        <div className="text-center text-slate-500">
          <svg
            className="mx-auto h-16 w-16 mb-4 opacity-30"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={1}
              d="M13 10V3L4 14h7v7l9-11h-7z"
            />
          </svg>
          <p className="text-lg font-medium">Nincs betöltött gráf</p>
          <p className="text-sm mt-1">
            Keresés cégnév alapján, vagy kattints egy node-ra a részletek megtekintéséhez
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="relative h-full">
      {/* Gráf jelmagyarázat */}
      <div className="absolute top-3 left-3 z-10 bg-white/90 rounded-lg p-3 text-xs shadow-sm border border-slate-200">
        <p className="font-semibold text-slate-700 mb-2">Jelmagyarázat</p>
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-green-500" />
            <span className="text-slate-600">Alacsony kockázat</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-yellow-500" />
            <span className="text-slate-600">Közepes kockázat</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-red-500" />
            <span className="text-slate-600">Magas kockázat</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-gray-400" />
            <span className="text-slate-600">Ismeretlen</span>
          </div>
        </div>
        <div className="mt-2 pt-2 border-t border-slate-200 space-y-1">
          <div className="flex items-center gap-2">
            <div className="w-6 h-px bg-slate-400" />
            <span className="text-slate-600">Kifizetés</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-6 h-px bg-purple-400 border-dashed border-t" />
            <span className="text-slate-600">Tulajdon</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-6 h-px bg-orange-400" />
            <span className="text-slate-600">Alvállalkozó</span>
          </div>
        </div>
      </div>

      {/* Node/él számláló */}
      <div className="absolute top-3 right-3 z-10 bg-white/90 rounded-lg px-3 py-2 text-xs shadow-sm border border-slate-200 text-slate-600">
        {data.total_nodes} csúcs · {data.total_edges} él
      </div>

      <CytoscapeComponent
        elements={elements}
        stylesheet={CYTOSCAPE_STYLESHEET}
        layout={{
          name: "cose",
          animate: true,
          animationDuration: 500,
          nodeRepulsion: () => 8000,
          idealEdgeLength: () => 100,
          edgeElasticity: () => 100,
          gravity: 0.25,
          numIter: 1000,
          initialTemp: 200,
          coolingFactor: 0.95,
          minTemp: 1.0,
        }}
        cy={handleCyInit}
        style={{ width: "100%", height: "100%" }}
        className="bg-slate-50"
      />
    </div>
  );
}
