"use client";

import React, { useState } from "react";
import { apiFetch } from "@/lib/api";
import { Button, Callout, Field, Input, Select } from "@/components/ui/primitives";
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
    <form onSubmit={submit} className="space-y-5" data-testid="project-create-form">
      <p className="text-[13px] leading-5 text-[var(--text-secondary)]">
        A project holds one building: its drawings, the rule checks and the reports. You can change these details later.
      </p>
      <Field label="Project name" htmlFor="pc-name" required>
        <Input id="pc-name" required placeholder="For example, Sunrise Apartments Block A" value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      <JurisdictionSelector value={location} onChange={setLocation} compact />
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Building type" htmlFor="pc-cat">
          <Select id="pc-cat" className="w-full" value={category} onChange={(e) => setCategory(e.target.value)}>
            {BUILDING_CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </Select>
        </Field>
        <Field label="How it will be used" htmlFor="pc-occ">
          <Select id="pc-occ" className="w-full" value={occupancy} onChange={(e) => setOccupancy(e.target.value)}>
            <option value="">Not sure yet</option>
            {(jur?.occupancy_types || []).map((o) => (
              <option key={o} value={o}>{o}</option>
            ))}
          </Select>
        </Field>
        <Field label="Notes" htmlFor="pc-desc" description="Optional. Plot number, client, phase…" className="sm:col-span-2">
          <Input id="pc-desc" placeholder="Plot number, client, phase…" value={description} onChange={(e) => setDescription(e.target.value)} />
        </Field>
      </div>
      {error && <Callout tone="error">{error}</Callout>}
      <div className="-mx-6 -mb-5 flex justify-end gap-2 border-t border-[var(--border-subtle)] bg-[var(--bg-panel)] px-6 py-4">
        {onCancel && (
          <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
        )}
        <Button type="submit" loading={busy}>{busy ? "Creating project…" : "Create project"}</Button>
      </div>
    </form>
  );
}
