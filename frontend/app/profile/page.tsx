"use client";

import React, { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Camera, Clock, Save, Trash2, Upload, UserCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { UserAvatar } from "@/components/UserAvatar";
import {
  Button,
  Card,
  Input,
  Modal,
  PageHeader,
} from "@/components/ui/primitives";
import { formatDateTime } from "@/lib/format";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { UserProfile } from "@/types";

const ALLOWED_IMAGE_TYPES = new Set([
  "image/jpeg",
  "image/jpg",
  "image/png",
  "image/webp",
]);

export default function ProfilePage() {
  const router = useRouter();
  const { _hasHydrated, token, user, setUser, pushToast } = useAppStore();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [org, setOrg] = useState(user?.organization || "");
  const [role, setRole] = useState(user?.professional_role || "");
  const [saving, setSaving] = useState(false);

  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [cropZoom, setCropZoom] = useState(1);
  const [uploadingAvatar, setUploadingAvatar] = useState(false);
  const [removeConfirmOpen, setRemoveConfirmOpen] = useState(false);

  useEffect(() => {
    if (!_hasHydrated) return;
    if (!token) {
      router.push("/login");
      return;
    }
    apiFetch<UserProfile>("/api/users/me")
      .then((u) => {
        setUser(u);
        setFullName(u.full_name);
        setOrg(u.organization || "");
        setRole(u.professional_role || "");
      })
      .catch(() => {});
  }, [_hasHydrated, token, router, setUser]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleFileSelected = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!ALLOWED_IMAGE_TYPES.has(file.type.toLowerCase())) {
      pushToast({
        title: "Invalid file format",
        description: "Only JPEG, PNG, and WebP profile images are allowed.",
        variant: "error",
      });
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      pushToast({
        title: "File too large",
        description: "Profile photo must be under 5 MB.",
        variant: "error",
      });
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPendingFile(file);
    setPreviewUrl(URL.createObjectURL(file));
    setCropZoom(1);
  };

  const handleUploadAvatar = async () => {
    if (!pendingFile) return;
    setUploadingAvatar(true);
    try {
      const fd = new FormData();
      fd.append("file", pendingFile);
      const updated = await apiFetch<UserProfile>("/api/users/me/avatar", {
        method: "POST",
        body: fd,
      });
      setUser(updated);
      setPendingFile(null);
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setPreviewUrl(null);
      pushToast({
        title: "Profile picture updated",
        description: "Your photo has been uploaded securely.",
        variant: "success",
      });
    } catch (err) {
      pushToast({
        title: "Upload failed",
        description: err instanceof Error ? err.message : "Could not upload",
        variant: "error",
      });
    } finally {
      setUploadingAvatar(false);
    }
  };

  const handleRemoveAvatar = async () => {
    setUploadingAvatar(true);
    try {
      const updated = await apiFetch<UserProfile>("/api/users/me/avatar", {
        method: "DELETE",
      });
      setUser(updated);
      setPendingFile(null);
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setPreviewUrl(null);
      setRemoveConfirmOpen(false);
      pushToast({
        title: "Photo removed",
        description: "Restored default initials avatar.",
        variant: "info",
      });
    } catch (err) {
      pushToast({
        title: "Removal failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setUploadingAvatar(false);
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await apiFetch<UserProfile>("/api/users/me", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName,
          organization: org,
          professional_role: role,
        }),
      });
      setUser(updated);
      pushToast({ title: "Profile updated", variant: "success" });
    } catch (err) {
      pushToast({
        title: "Update failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setSaving(false);
    }
  };

  if (!token) return null;

  return (
    <AppShell>
      <div className="mx-auto flex max-w-3xl flex-col gap-8">
        <PageHeader
          title="Profile"
          icon={<UserCircle />}
          subtitle="Your name, photo and professional details, as they appear on reports and in the audit trail."
        />

        {/* Profile Picture Upload Card */}
        <Card>
          <h2 className="mb-5 text-[17px] font-semibold tracking-[-0.02em]">Profile picture</h2>
          <div className="flex flex-col items-start gap-6 @xl:flex-row @xl:items-center">
            <div className="relative">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                aria-label="Change profile picture"
                className="group relative overflow-hidden rounded-full cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-primary)]"
              >
                <div
                  style={{ transform: `scale(${previewUrl ? cropZoom : 1})` }}
                  className="transition-transform"
                >
                  <UserAvatar size="xl" previewUrl={previewUrl} />
                </div>
                <span className="absolute inset-0 flex items-center justify-center rounded-full bg-black/45 opacity-0 transition-opacity group-hover:opacity-100">
                  <Camera className="h-5 w-5 text-white" />
                </span>
              </button>
              <input
                ref={fileInputRef}
                type="file"
                data-testid="avatar-file-input"
                accept="image/jpeg,image/png,image/webp"
                onChange={handleFileSelected}
                className="hidden"
              />
            </div>

            <div className="flex-1 space-y-3">
              <div>
                <p className="text-[14px] font-medium text-[var(--text-primary)]">
                  Click the avatar or select an image file (JPEG, PNG, or WebP,
                  max 5 MB).
                </p>
                <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
                  Stored securely via authenticated upload; SVG and executable
                  files are blocked.
                </p>
              </div>

              {previewUrl && (
                <div className="flex flex-wrap items-center gap-3 rounded-[12px] bg-[var(--bg-panel)] p-3 text-[13px]">
                  <label className="flex items-center gap-2">
                    <span>Preview Zoom</span>
                    <input
                      type="range"
                      min={1}
                      max={1.6}
                      step={0.05}
                      value={cropZoom}
                      onChange={(e) => setCropZoom(Number(e.target.value))}
                      
                    />
                  </label>
                  <Button
                    size="sm"
                    onClick={handleUploadAvatar}
                    disabled={uploadingAvatar}
                    data-testid="save-avatar-btn"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    {uploadingAvatar ? "Uploading..." : "Save Photo"}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      setPendingFile(null);
                      if (previewUrl) URL.revokeObjectURL(previewUrl);
                      setPreviewUrl(null);
                    }}
                  >
                    Cancel
                  </Button>
                </div>
              )}

              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => fileInputRef.current?.click()}
                >
                  <Camera className="h-3.5 w-3.5" />
                  Choose Photo
                </Button>
                {(user?.profile_image_url || previewUrl) && (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    data-testid="remove-avatar-btn"
                    onClick={() => setRemoveConfirmOpen(true)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-[var(--status-fail)]" />
                    Remove Photo
                  </Button>
                )}
              </div>
            </div>
          </div>
        </Card>

        {/* Professional Details Form */}
        <Card>
          <h2 className="mb-5 text-[17px] font-semibold tracking-[-0.02em]">Professional details</h2>
          <form onSubmit={handleSaveProfile} className="flex flex-col gap-5">
            <div className="grid gap-5 @xl:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-[13px] font-medium text-[var(--text-primary)]">
                  Full Name
                </label>
                <Input
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
              <div>
                <label className="mb-1.5 block text-[13px] font-medium text-[var(--text-primary)]">
                  Email (Immutable)
                </label>
                <Input disabled value={user?.email || ""} />
              </div>
              <div>
                <label className="mb-1.5 block text-[13px] font-medium text-[var(--text-primary)]">
                  Organization
                </label>
                <Input value={org} onChange={(e) => setOrg(e.target.value)} />
              </div>
              <div>
                <label className="mb-1.5 block text-[13px] font-medium text-[var(--text-primary)]">
                  Professional Role
                </label>
                <Input value={role} onChange={(e) => setRole(e.target.value)} />
              </div>
            </div>

            <div className="grid gap-4 rounded-[14px] bg-[var(--bg-panel)] p-4 text-[13px] @xl:grid-cols-2">
              <div className="flex items-center gap-2.5 text-[var(--text-secondary)]">
                <Clock className="h-4 w-4 text-[var(--accent-primary)]" />
                <div>
                  <div className="font-medium text-[var(--text-primary)]">
                    Account Created
                  </div>
                  <div>
                    {formatDateTime(user?.created_at)}
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-2.5 text-[var(--text-secondary)]">
                <Clock className="h-4 w-4 text-[var(--status-pass)]" />
                <div>
                  <div className="font-medium text-[var(--text-primary)]">
                    Last Login
                  </div>
                  <div>
                    {formatDateTime(user?.last_login_at)}
                  </div>
                </div>
              </div>
            </div>

            <Button type="submit" loading={saving} className="self-start">
              <Save className="h-4 w-4" />
              {saving ? "Saving..." : "Save Profile"}
            </Button>
          </form>
        </Card>

        <Modal
          open={removeConfirmOpen}
          onClose={() => setRemoveConfirmOpen(false)}
          title="Remove Profile Picture?"
        >
          <p className="text-sm leading-6 text-[var(--text-secondary)]">
            This will delete your stored profile picture and restore the default
            initials avatar across the sidebar and account menu.
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setRemoveConfirmOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              disabled={uploadingAvatar}
              onClick={handleRemoveAvatar}
              data-testid="confirm-remove-avatar-btn"
            >
              Remove Photo
            </Button>
          </div>
        </Modal>
      </div>
    </AppShell>
  );
}
