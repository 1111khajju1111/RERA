"use client";

import React, { useState } from "react";
import { apiFetch } from "@/lib/api";
import { Button, Input, Select } from "@/components/ui/primitives";
import { JurisdictionSelector, useJurisdictions, type LocationValue } from "@/components/JurisdictionSelector";
import type { Project } from "@/types";

export const BUILDING_CATEGORIES = ["Residential", "Commercial", "Mixed-use", "Institutional", "Industrial"];

/** Step 1 of the guided workflow: create a project with its location in India. */
export function ProjectCreateForm({
  onCreated,
  onCancel,
}: {
  onCreated: (p: Project) => void;
  onCancel?: () => void;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("Residential");
  const [occupancy, setOccupancy] = useState("");
  const { data: jur } = useJurisdictions();
  const [location, setLocation] = useState<LocationValue>({ state_code: null, city: null, local_authority: null });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!name.trim()) return setError("Give the project a name so you can find it later.");
    if (!location.state_code) return setError("Choose the State or Union Territory where the building is.");
    setBusy(true);
    try {
      const created = await apiFetch<Project>("/api/projects", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          description: description.trim() || null,
          building_category: category,
          occupancy_type: occupancy || null,
          country_code: "IN",
          ...location,
        }),
      });
      onCreated(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The project could not be created. Try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-4" data-testid="project-create-form">
      <p className="text-sm text-[var(--text-secondary)]">
        A project holds one building: its drawings, the rule checks and the reports. You can change these details later.
      </p>
      <div>
        <label className="mb-1.5 block text-sm font-medium" htmlFor="pc-name">Project name</label>
        <Input id="pc-name" required placeholder="For example, Sunrise Apartments Block A" value={name} onChange={(e) => setName(e.target.value)} />
      </div>
      <JurisdictionSelector value={location} onChange={setLocation} compact />
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="mb-1.5 block text-sm font-medium" htmlFor="pc-cat">Building type</label>
          <Select id="pc-cat" className="w-full" value={category} onChange={(e) => setCategory(e.target.value)}>
            {BUILDING_CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </Select>
        </div>
        <div>
          <label className="mb-1.5 block text-sm font-medium" htmlFor="pc-occ">How it will be used</label>
          <Select id="pc-occ" className="w-full" value={occupancy} onChange={(e) => setOccupancy(e.target.value)}>
            <option value="">Not sure yet</option>
            {(jur?.occupancy_types || []).map((o) => (
              <option key={o} value={o}>{o}</option>
            ))}
          </Select>
        </div>
        <div className="sm:col-span-2">
          <label className="mb-1.5 block text-sm font-medium" htmlFor="pc-desc">Notes (optional)</label>
          <Input id="pc-desc" placeholder="Plot number, client, phase…" value={description} onChange={(e) => setDescription(e.target.value)} />
        </div>
      </div>
      {error && (
        <p role="alert" className="status-review rounded-[4px] px-3 py-2 text-sm">{error}</p>
      )}
      <div className="flex justify-end gap-2 pt-1">
        {onCancel && (
          <Button type="button" variant="ghost" onClick={onCancel}>Cancel</Button>
        )}
        <Button type="submit" disabled={busy}>{busy ? "Creating project…" : "Create project"}</Button>
      </div>
    </form>
  );
}
