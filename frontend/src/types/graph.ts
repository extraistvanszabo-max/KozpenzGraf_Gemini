/**
 * TypeScript típusok — KözpénzGráf gráf adatstruktúrák
 *
 * A backend API válaszainak és a Cytoscape.js elemek típusait definiálja.
 */

// ---------------------------------------------------------------------------
// Gráf alap típusok
// ---------------------------------------------------------------------------

/** Node típusa — az entitás kategóriája */
export type NodeType = "company" | "institution" | "person" | "tender" | "contract";

/** Él típusa — a kapcsolat jellege */
export type EdgeType = "pays_contract" | "owns" | "subcontracts";

/** Node adattartalma */
export interface GraphNodeData {
  id: string;
  label: string;
  node_type: NodeType;
  /** Pénzügyi súly — node méretezéshez (Ft) */
  total_value?: number;
  /** Kockázati pontszám (0.0–1.0) — szín meghatározásához */
  risk_score?: number;
  /** Típus-specifikus metaadatok */
  meta: Record<string, unknown>;
}

/** Cytoscape.js-kompatibilis node */
export interface GraphNode {
  data: GraphNodeData;
  group: "nodes";
}

/** Él adattartalma */
export interface GraphEdgeData {
  id: string;
  source: string;
  target: string;
  edge_type: EdgeType;
  /** Pénzáramlás összege — él vastagsághoz */
  amount?: number;
  label?: string;
  meta: Record<string, unknown>;
}

/** Cytoscape.js-kompatibilis él */
export interface GraphEdge {
  data: GraphEdgeData;
  group: "edges";
}

/** Szomszédsági gráf lekérdezés válasz */
export interface GraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  total_nodes: number;
  total_edges: number;
  center_node_id: string;
  depth: number;
}

// ---------------------------------------------------------------------------
// Entitás profil típusok
// ---------------------------------------------------------------------------

/** Cég profil */
export interface CompanyProfile {
  id: string;
  tax_id?: string;
  registration_no?: string;
  name: string;
  address?: string;
  founded_date?: string;
  total_contract_value?: number;
  contract_count: number;
  tender_count: number;
  top_institutions: Array<{
    name: string;
    total_value: number;
  }>;
}

/** Intézmény profil */
export interface InstitutionProfile {
  id: string;
  org_id?: string;
  name: string;
  type: string;
  level?: number;
  total_spent?: number;
  contract_count: number;
  top_companies: Array<{
    name: string;
    total_value: number;
  }>;
}

/** Személy profil */
export interface PersonProfile {
  id: string;
  name: string;
  birth_year?: number;
  role?: string;
  owned_companies: Array<{
    company_id: string;
    company_name: string;
    share_pct?: number;
  }>;
}

/** Tender profil */
export interface TenderProfile {
  id: string;
  tender_id: string;
  cpv?: string;
  estimated_value?: number;
  final_value?: number;
  currency: string;
  notice_date?: string;
  submission_deadline?: string;
  procedure_type?: string;
  num_bidders?: number;
}

/** Entitás profil unió típus */
export type EntityProfile =
  | CompanyProfile
  | InstitutionProfile
  | PersonProfile
  | TenderProfile;

// ---------------------------------------------------------------------------
// UI állapot típusok
// ---------------------------------------------------------------------------

/** Szűrő állapot */
export interface FilterState {
  dateFrom?: Date;
  dateTo?: Date;
  minValue?: number;
  maxValue?: number;
  cpvCode?: string;
  nodeTypes: NodeType[];
}

/** Gráf adatbetöltési állapot */
export interface GraphDataState {
  data: GraphResponse | null;
  isLoading: boolean;
  error: string | null;
}

/** Kijelölt node részletei */
export interface SelectedNode {
  id: string;
  type: NodeType;
  profile: EntityProfile | null;
  isLoadingProfile: boolean;
}
