"use client";

import React, { useEffect, useId, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, MapPin, Search } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { CoverageBadge, Input, Select, cn } from "@/components/ui/primitives";
import type { JurisdictionItem, JurisdictionList } from "@/types";

export interface LocationValue {
  state_code: string | null;
  city: string | null;
  local_authority: string | null;
}

export function useJurisdictions() {
  return useQuery({
    queryKey: ["jurisdictions"],
    queryFn: () => apiFetch<JurisdictionList>("/api/jurisdictions"),
    staleTime: 5 * 60 * 1000,
  });
}

const OTHER = "__other__";

/**
 * India location picker: searchable State / Union Territory list (all 36), then city and
 * local authority. Every option shows whether checked building rules exist for that place.
 */
export function JurisdictionSelector({
  value,
  onChange,
  compact = false,
}: {
  value: LocationValue;
  onChange: (v: LocationValue) => void;
  compact?: boolean;
}) {
  const { data, isLoading, isError } = useJurisdictions();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [activeIdx, setActiveIdx] = useState(0);
  const [customCity, setCustomCity] = useState(false);
  const [customAuthority, setCustomAuthority] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);
  const listId = useId();

  const selected: JurisdictionItem | undefined = useMemo(
    () => data?.items.find((j) => j.code === value.state_code),
    [data, value.state_code]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const items = data?.items ?? [];
    if (!q) return items;
    return items.filter(
      (j) =>
        j.name.toLowerCase().includes(q) ||
        j.code.toLowerCase() === q ||
        j.cities.some((c) => c.name.toLowerCase().includes(q))
    );
  }, [data, query]);

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  const pick = (j: JurisdictionItem) => {
    onChange({ state_code: j.code, city: null, local_authority: null });
    setCustomCity(false);
    setCustomAuthority(false);
    setQuery("");
    setOpen(false);
  };

  const city = selected?.cities.find((c) => c.name === value.city);

  return (
    <div className={cn("space-y-3", compact && "space-y-2")} ref={wrapRef}>
      <div>
        <label className="mb-1.5 block text-[13px] font-medium text-[var(--text-primary)]">
          State or Union Territory
        </label>
        <div className="relative">
          <button
            type="button"
            data-testid="state-selector"
            aria-haspopup="listbox"
            aria-expanded={open}
            aria-controls={listId}
            onClick={() => setOpen((o) => !o)}
            className="flex h-10 w-full cursor-pointer items-center justify-between gap-2 rounded-[var(--radius-control)] border border-[var(--border-strong)]/70 bg-[var(--bg-surface)] px-3.5 text-left text-sm transition-colors hover:border-[var(--border-strong)] focus:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--accent-ring)]"
          >
            <span className="flex min-w-0 items-center gap-2">
              <MapPin className="h-4 w-4 shrink-0 text-[var(--text-muted)]" aria-hidden />
              <span className={cn("truncate", !selected && "text-[var(--text-muted)]")}>
                {selected ? `${selected.name}${selected.kind === "UT" ? " (Union Territory)" : ""}` : isLoading ? "Loading places…" : "Choose where the building is"}
              </span>
            </span>
            <ChevronDown className={cn("h-4 w-4 shrink-0 transition-transform", open && "rotate-180")} aria-hidden />
          </button>

          <AnimatePresence>
            {open && (
              <motion.div
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.16, ease: [0.22, 1, 0.36, 1] }}
                className="absolute z-40 mt-1.5 w-full overflow-hidden rounded-[14px] border border-[var(--border-subtle)] bg-[var(--bg-elevated)] shadow-[var(--shadow-popover)]"
                style={{ boxShadow: "var(--shadow-popover)" }}
              >
                <div className="flex items-center gap-2 border-b border-[var(--border-subtle)] px-3">
                  <Search className="h-4 w-4 text-[var(--text-muted)]" aria-hidden />
                  <input
                    autoFocus
                    value={query}
                    onChange={(e) => {
                      setQuery(e.target.value);
                      setActiveIdx(0);
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "ArrowDown") {
                        e.preventDefault();
                        setActiveIdx((i) => Math.min(i + 1, filtered.length - 1));
                      } else if (e.key === "ArrowUp") {
                        e.preventDefault();
                        setActiveIdx((i) => Math.max(i - 1, 0));
                      } else if (e.key === "Enter" && filtered[activeIdx]) {
                        e.preventDefault();
                        pick(filtered[activeIdx]);
                      } else if (e.key === "Escape") {
                        setOpen(false);
                      }
                    }}
                    placeholder="Search a state, UT or city"
                    aria-label="Search a state, union territory or city"
                    className="w-full bg-transparent py-2.5 text-sm outline-none focus-visible:outline-none placeholder:text-[var(--text-muted)]"
                  />
                </div>
                <ul id={listId} role="listbox" className="max-h-72 overflow-y-auto py-1">
                  {isError && (
                    <li className="px-3 py-2 text-sm text-[var(--text-secondary)]">
                      We could not load the list of places. Check that the server is running, then try again.
                    </li>
                  )}
                  {filtered.length === 0 && !isLoading && !isError && (
                    <li className="px-3 py-2 text-sm text-[var(--text-secondary)]">No State, UT or city matches “{query}”.</li>
                  )}
                  {filtered.map((j, i) => (
                    <li
                      key={j.code}
                      role="option"
                      aria-selected={j.code === value.state_code}
                      onMouseEnter={() => setActiveIdx(i)}
                      onClick={() => pick(j)}
                      className={cn(
                        "flex cursor-pointer items-center justify-between gap-3 px-3 py-2 text-sm",
                        i === activeIdx && "bg-[var(--bg-panel)]",
                        j.code === value.state_code && "font-semibold"
                      )}
                    >
                      <span className="min-w-0 truncate">
                        {j.name}
                        {j.kind === "UT" && <span className="ml-1.5 text-xs text-[var(--text-muted)]">UT</span>}
                      </span>
                      <CoverageBadge status={j.coverage.status} message={j.coverage.plain_message} />
                    </li>
                  ))}
                </ul>
                {data && (
                  <div className="border-t border-[var(--border-subtle)] px-3 py-2 text-xs text-[var(--text-muted)]">
                    {data.total_states} states and {data.total_union_territories} union territories. Being listed does not mean rules are available.
                  </div>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {selected && (
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-[13px] font-medium">City</label>
            {customCity ? (
              <Input
                value={value.city ?? ""}
                onChange={(e) => onChange({ ...value, city: e.target.value || null, local_authority: null })}
                placeholder="Type the city or town"
              />
            ) : (
              <Select
                className="w-full"
                data-testid="city-selector"
                value={value.city ?? ""}
                onChange={(e) => {
                  if (e.target.value === OTHER) {
                    setCustomCity(true);
                    onChange({ ...value, city: null, local_authority: null });
                  } else onChange({ ...value, city: e.target.value || null, local_authority: null });
                }}
              >
                <option value="">Choose a city (optional)</option>
                {selected.cities.map((c) => (
                  <option key={c.name} value={c.name}>{c.name}</option>
                ))}
                <option value={OTHER}>My city is not listed</option>
              </Select>
            )}
          </div>
          <div>
            <label className="mb-1.5 block text-[13px] font-medium">Local authority</label>
            {customAuthority || customCity || !city || city.local_authorities.length === 0 ? (
              <Input
                value={value.local_authority ?? ""}
                onChange={(e) => onChange({ ...value, local_authority: e.target.value || null })}
                placeholder="Municipal corporation or development authority"
              />
            ) : (
              <Select
                className="w-full"
                value={value.local_authority ?? ""}
                onChange={(e) => {
                  if (e.target.value === OTHER) {
                    setCustomAuthority(true);
                    onChange({ ...value, local_authority: null });
                  } else onChange({ ...value, local_authority: e.target.value || null });
                }}
              >
                <option value="">Choose (optional)</option>
                {city.local_authorities.map((a) => (
                  <option key={a} value={a}>{a}</option>
                ))}
                <option value={OTHER}>Another authority</option>
              </Select>
            )}
          </div>
        </div>
      )}

      {selected && (
        <div className="rounded-[12px] bg-[var(--bg-panel)] p-3.5 text-[13px]" data-testid="coverage-note">
          <div className="mb-1 flex flex-wrap items-center gap-2">
            <CoverageBadge status={selected.coverage.status} />
            <span className="text-xs text-[var(--text-muted)]">
              {selected.coverage.state_rule_count} state rule{selected.coverage.state_rule_count === 1 ? "" : "s"} ·{" "}
              {selected.coverage.state_verified_rule_count} verified · {selected.coverage.central_rule_count} central RERA rule
            </span>
          </div>
          <p className="text-[var(--text-secondary)]">{selected.coverage.plain_message}</p>
          {!compact && (
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              City and authority names are a reference list. Please confirm the competent authority for your plot.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
