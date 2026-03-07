/**
 * NodeDetail komponens — kijelölt node részletes adatai
 *
 * A gráfban kattintott node típusától függően más-más profil adatokat
 * jelenít meg (cég, intézmény, személy, tender).
 */

import type {
  EntityProfile,
  CompanyProfile,
  InstitutionProfile,
  PersonProfile,
  TenderProfile,
  NodeType,
} from "@/types/graph";

interface NodeDetailProps {
  nodeId: string | null;
  nodeType: NodeType | null;
  profile: EntityProfile | null;
  isLoading: boolean;
  onClose: () => void;
}

/** Összeg formázása magyar formátumban */
function formatHUF(value?: number): string {
  if (!value) return "—";
  if (value >= 1_000_000_000) {
    return `${(value / 1_000_000_000).toFixed(2)} Mrd Ft`;
  }
  if (value >= 1_000_000) {
    return `${(value / 1_000_000).toFixed(1)} M Ft`;
  }
  return `${value.toLocaleString("hu-HU")} Ft`;
}

/** Kockázati badge */
function RiskBadge({ score }: { score?: number }) {
  if (score === undefined) return null;

  const label = score < 0.33 ? "Alacsony" : score < 0.66 ? "Közepes" : "Magas";
  const className =
    score < 0.33
      ? "bg-green-100 text-green-800"
      : score < 0.66
        ? "bg-yellow-100 text-yellow-800"
        : "bg-red-100 text-red-800";

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${className}`}>
      Kockázat: {label} ({(score * 100).toFixed(0)}%)
    </span>
  );
}

/** Cég profil megjelenítő */
function CompanyDetail({ profile }: { profile: CompanyProfile }) {
  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
          Alapadatok
        </h3>
        <dl className="mt-2 space-y-1">
          {profile.tax_id && (
            <div className="flex justify-between text-sm">
              <dt className="text-slate-500">Adószám</dt>
              <dd className="font-mono text-slate-900">{profile.tax_id}</dd>
            </div>
          )}
          {profile.registration_no && (
            <div className="flex justify-between text-sm">
              <dt className="text-slate-500">Cégjegyzékszám</dt>
              <dd className="font-mono text-slate-900">{profile.registration_no}</dd>
            </div>
          )}
          {profile.address && (
            <div className="text-sm">
              <dt className="text-slate-500">Cím</dt>
              <dd className="text-slate-900 mt-0.5">{profile.address}</dd>
            </div>
          )}
          {profile.founded_date && (
            <div className="flex justify-between text-sm">
              <dt className="text-slate-500">Alapítva</dt>
              <dd className="text-slate-900">{profile.founded_date}</dd>
            </div>
          )}
        </dl>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
          Közpénz statisztikák
        </h3>
        <dl className="mt-2 space-y-1">
          <div className="flex justify-between text-sm">
            <dt className="text-slate-500">Összes szerződés</dt>
            <dd className="font-semibold text-slate-900">
              {formatHUF(profile.total_contract_value)}
            </dd>
          </div>
          <div className="flex justify-between text-sm">
            <dt className="text-slate-500">Szerződések száma</dt>
            <dd className="text-slate-900">{profile.contract_count}</dd>
          </div>
        </dl>
      </div>

      {profile.top_institutions.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
            Top megrendelők
          </h3>
          <ul className="mt-2 space-y-1">
            {profile.top_institutions.map((inst, i) => (
              <li key={i} className="flex justify-between text-sm">
                <span className="text-slate-700 truncate max-w-[150px]" title={inst.name}>
                  {inst.name}
                </span>
                <span className="text-slate-900 font-medium ml-2 shrink-0">
                  {formatHUF(inst.total_value)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

/** Intézmény profil megjelenítő */
function InstitutionDetail({ profile }: { profile: InstitutionProfile }) {
  const typeLabels: Record<string, string> = {
    ministry: "Minisztérium",
    agency: "Ügynökség/Hivatal",
    soe: "Állami vállalat",
    municipality: "Önkormányzat",
  };

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
          Alapadatok
        </h3>
        <dl className="mt-2 space-y-1">
          <div className="flex justify-between text-sm">
            <dt className="text-slate-500">Típus</dt>
            <dd className="text-slate-900">{typeLabels[profile.type] || profile.type}</dd>
          </div>
          {profile.org_id && (
            <div className="flex justify-between text-sm">
              <dt className="text-slate-500">PIR azonosító</dt>
              <dd className="font-mono text-slate-900">{profile.org_id}</dd>
            </div>
          )}
        </dl>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
          Kiadások
        </h3>
        <dl className="mt-2 space-y-1">
          <div className="flex justify-between text-sm">
            <dt className="text-slate-500">Összes kifizetés</dt>
            <dd className="font-semibold text-slate-900">
              {formatHUF(profile.total_spent)}
            </dd>
          </div>
          <div className="flex justify-between text-sm">
            <dt className="text-slate-500">Szerződések száma</dt>
            <dd className="text-slate-900">{profile.contract_count}</dd>
          </div>
        </dl>
      </div>

      {profile.top_companies.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
            Top nyertesek
          </h3>
          <ul className="mt-2 space-y-1">
            {profile.top_companies.map((co, i) => (
              <li key={i} className="flex justify-between text-sm">
                <span className="text-slate-700 truncate max-w-[150px]" title={co.name}>
                  {co.name}
                </span>
                <span className="text-slate-900 font-medium ml-2 shrink-0">
                  {formatHUF(co.total_value)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

/** Személy profil megjelenítő */
function PersonDetail({ profile }: { profile: PersonProfile }) {
  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
          Alapadatok
        </h3>
        <dl className="mt-2 space-y-1">
          {profile.birth_year && (
            <div className="flex justify-between text-sm">
              <dt className="text-slate-500">Születési év</dt>
              <dd className="text-slate-900">{profile.birth_year}</dd>
            </div>
          )}
          {profile.role && (
            <div className="flex justify-between text-sm">
              <dt className="text-slate-500">Szerepkör</dt>
              <dd className="text-slate-900">{profile.role}</dd>
            </div>
          )}
        </dl>
      </div>

      {profile.owned_companies.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
            Érdekeltségek
          </h3>
          <ul className="mt-2 space-y-1">
            {profile.owned_companies.map((co, i) => (
              <li key={i} className="text-sm">
                <span className="text-slate-700">{co.company_name}</span>
                {co.share_pct && (
                  <span className="text-slate-500 ml-2">({co.share_pct}%)</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

/** Tender profil megjelenítő */
function TenderDetail({ profile }: { profile: TenderProfile }) {
  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
          Tender adatok
        </h3>
        <dl className="mt-2 space-y-1">
          <div className="flex justify-between text-sm">
            <dt className="text-slate-500">Tender ID</dt>
            <dd className="font-mono text-slate-900 text-xs">{profile.tender_id}</dd>
          </div>
          {profile.cpv && (
            <div className="flex justify-between text-sm">
              <dt className="text-slate-500">CPV kód</dt>
              <dd className="font-mono text-slate-900">{profile.cpv}</dd>
            </div>
          )}
          {profile.procedure_type && (
            <div className="text-sm">
              <dt className="text-slate-500">Eljárástípus</dt>
              <dd className="text-slate-900 mt-0.5">{profile.procedure_type}</dd>
            </div>
          )}
          <div className="flex justify-between text-sm">
            <dt className="text-slate-500">Becsült érték</dt>
            <dd className="text-slate-900">{formatHUF(profile.estimated_value)}</dd>
          </div>
          <div className="flex justify-between text-sm">
            <dt className="text-slate-500">Végső érték</dt>
            <dd className="font-semibold text-slate-900">{formatHUF(profile.final_value)}</dd>
          </div>
          {profile.num_bidders !== undefined && (
            <div className="flex justify-between text-sm">
              <dt className="text-slate-500">Ajánlattevők száma</dt>
              <dd
                className={`font-medium ${profile.num_bidders === 1 ? "text-red-600" : "text-slate-900"}`}
              >
                {profile.num_bidders}
                {profile.num_bidders === 1 && (
                  <span className="ml-1 text-xs">(!) versenytárs nélkül</span>
                )}
              </dd>
            </div>
          )}
        </dl>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Fő komponens
// ---------------------------------------------------------------------------

const NODE_TYPE_NAMES: Record<string, string> = {
  company: "Cég",
  institution: "Intézmény",
  person: "Személy",
  tender: "Tender",
  contract: "Szerződés",
};

export function NodeDetail({
  nodeId,
  nodeType,
  profile,
  isLoading,
  onClose,
}: NodeDetailProps) {
  if (!nodeId) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400 text-sm">
        Kattints egy node-ra a részletek megtekintéséhez
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="flex items-start justify-between p-4 border-b border-slate-200">
        <div>
          <span className="inline-block text-xs font-medium text-blue-700 bg-blue-100 px-2 py-0.5 rounded mb-1">
            {nodeType ? NODE_TYPE_NAMES[nodeType] : "Entitás"}
          </span>
          {profile && "name" in profile && (
            <h2 className="text-base font-semibold text-slate-900 leading-tight">
              {profile.name}
            </h2>
          )}
        </div>
        <button
          onClick={onClose}
          className="text-slate-400 hover:text-slate-600 transition-colors"
          aria-label="Panel bezárása"
        >
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      {/* Tartalom */}
      <div className="flex-1 overflow-y-auto p-4">
        {isLoading ? (
          <div className="flex items-center justify-center h-32">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
          </div>
        ) : !profile ? (
          <p className="text-slate-500 text-sm">Nincs elérhető adat.</p>
        ) : (
          <>
            {nodeType === "company" && (
              <CompanyDetail profile={profile as CompanyProfile} />
            )}
            {nodeType === "institution" && (
              <InstitutionDetail profile={profile as InstitutionProfile} />
            )}
            {nodeType === "person" && (
              <PersonDetail profile={profile as PersonProfile} />
            )}
            {nodeType === "tender" && (
              <TenderDetail profile={profile as TenderProfile} />
            )}
          </>
        )}
      </div>

      {/* Footer — node ID */}
      <div className="p-3 border-t border-slate-200 bg-slate-50">
        <p className="text-xs text-slate-400 font-mono truncate" title={nodeId}>
          {nodeId}
        </p>
      </div>
    </div>
  );
}
