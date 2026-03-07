/**
 * SearchBar komponens — cégnév alapú keresés
 *
 * A /api/v1/entity/company végponton keres cég neve alapján.
 * Debounced input — 400ms várakozás gépelés után.
 */

import { useState, useRef, useCallback } from "react";
import type { NodeType } from "@/types/graph";

interface SearchResult {
  id: string;
  name: string;
  type: NodeType;
  subtitle?: string;
}

interface SearchBarProps {
  onSelect: (nodeId: string, nodeType: NodeType) => void;
}

/** Debounce hook */
function useDebounce<T extends (...args: Parameters<T>) => void>(
  fn: T,
  delay: number
): T {
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  return useCallback(
    ((...args: Parameters<T>) => {
      if (timerRef.current) clearTimeout(timerRef.current);
      timerRef.current = setTimeout(() => fn(...args), delay);
    }) as T,
    [fn, delay]
  );
}

export function SearchBar({ onSelect }: SearchBarProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [isOpen, setIsOpen] = useState(false);

  /** Keresés végrehajtása — TODO: API integráció (MVP-1) */
  const performSearch = useCallback(async (searchQuery: string) => {
    if (searchQuery.length < 2) {
      setResults([]);
      setIsOpen(false);
      return;
    }

    setIsSearching(true);
    try {
      // TODO: Implement actual search API call
      // const response = await apiClient.get('/search', { params: { q: searchQuery, type: 'company' } });
      // setResults(response.data.results);

      // Mock eredmények (API integráció nélkül)
      await new Promise((resolve) => setTimeout(resolve, 200));
      const mockResults: SearchResult[] = [
        {
          id: "mock-id-1",
          name: `${searchQuery} Kft.`,
          type: "company",
          subtitle: "12345678-2-42",
        },
        {
          id: "mock-id-2",
          name: `${searchQuery} Zrt.`,
          type: "company",
          subtitle: "87654321-1-13",
        },
      ];
      setResults(mockResults);
      setIsOpen(true);
    } catch (error) {
      console.error("Keresési hiba:", error);
      setResults([]);
    } finally {
      setIsSearching(false);
    }
  }, []);

  const debouncedSearch = useDebounce(performSearch, 400);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setQuery(value);
    debouncedSearch(value);
  };

  const handleSelect = (result: SearchResult) => {
    setQuery(result.name);
    setIsOpen(false);
    onSelect(result.id, result.type);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") {
      setIsOpen(false);
    }
  };

  return (
    <div className="relative flex-1 max-w-lg">
      <div className="relative">
        {/* Keresés ikon */}
        <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
          {isSearching ? (
            <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          ) : (
            <svg
              className="h-4 w-4 text-slate-400"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
              />
            </svg>
          )}
        </div>

        <input
          type="text"
          value={query}
          onChange={handleInputChange}
          onKeyDown={handleKeyDown}
          onFocus={() => results.length > 0 && setIsOpen(true)}
          placeholder="Keresés cégnév alapján..."
          className="block w-full pl-10 pr-4 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent placeholder-slate-400"
          aria-label="Cég keresése"
          aria-expanded={isOpen}
          aria-haspopup="listbox"
          role="combobox"
          aria-autocomplete="list"
        />

        {/* Törlés gomb */}
        {query && (
          <button
            onClick={() => {
              setQuery("");
              setResults([]);
              setIsOpen(false);
            }}
            className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600"
            aria-label="Keresés törlése"
          >
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M6 18L18 6M6 6l12 12"
              />
            </svg>
          </button>
        )}
      </div>

      {/* Lenyíló találati lista */}
      {isOpen && results.length > 0 && (
        <ul
          role="listbox"
          className="absolute z-50 mt-1 w-full bg-white border border-slate-200 rounded-lg shadow-lg max-h-60 overflow-auto"
        >
          {results.map((result) => (
            <li
              key={result.id}
              role="option"
              aria-selected={false}
              onClick={() => handleSelect(result)}
              className="px-4 py-2.5 cursor-pointer hover:bg-slate-50 flex items-center gap-3"
            >
              {/* Típus ikon */}
              <div className="shrink-0 w-6 h-6 rounded-full bg-blue-100 flex items-center justify-center">
                <svg
                  className="w-3 h-3 text-blue-600"
                  fill="currentColor"
                  viewBox="0 0 20 20"
                >
                  <path
                    fillRule="evenodd"
                    d="M4 4a2 2 0 012-2h8a2 2 0 012 2v12a1 1 0 110 2H4a1 1 0 110-2V4zm3 1h2v2H7V5zm2 4H7v2h2V9zm2-4h2v2h-2V5zm2 4h-2v2h2V9z"
                    clipRule="evenodd"
                  />
                </svg>
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-slate-900 truncate">
                  {result.name}
                </p>
                {result.subtitle && (
                  <p className="text-xs text-slate-500 font-mono">{result.subtitle}</p>
                )}
              </div>
              <span className="shrink-0 text-xs text-slate-400">Cég</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
