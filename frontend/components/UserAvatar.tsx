"use client";

import React, { useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { cn } from "@/components/ui/primitives";

export function UserAvatar({
  size = "sm",
  previewUrl,
  className,
}: {
  size?: "sm" | "md" | "lg" | "xl";
  previewUrl?: string | null;
  className?: string;
}) {
  const { user, token } = useAppStore();
  const [blobUrl, setBlobUrl] = useState<string | null>(null);

  const imageKey = user?.profile_image_url;

  useEffect(() => {
    if (previewUrl) {
      setBlobUrl(null);
      return;
    }
    if (!imageKey || !token) {
      setBlobUrl(null);
      return;
    }

    let active = true;
    let createdUrl: string | null = null;
    const url = imageKey.startsWith("http")
      ? imageKey
      : `${API_BASE_URL}${imageKey}`;

    fetch(url, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (!res.ok) throw new Error("Avatar unavailable");
        return res.blob();
      })
      .then((blob) => {
        if (!active) return;
        createdUrl = URL.createObjectURL(blob);
        setBlobUrl(createdUrl);
      })
      .catch(() => {
        if (active) setBlobUrl(null);
      });

    return () => {
      active = false;
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [imageKey, token, previewUrl]);

  const sizeMap = {
    sm: "h-8 w-8 text-xs",
    md: "h-10 w-10 text-sm",
    lg: "h-14 w-14 text-base",
    xl: "h-24 w-24 text-2xl",
  };

  const initials = (user?.full_name || user?.email || "RA")
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || "")
    .join("");

  const displaySrc = previewUrl || blobUrl;

  if (displaySrc) {
    return (
      <img
        src={displaySrc}
        alt={user?.full_name || "User avatar"}
        className={cn(
          "shrink-0 rounded-full border border-[var(--border-strong)] object-cover",
          sizeMap[size],
          className
        )}
      />
    );
  }

  return (
    <div
      className={cn(
        "flex shrink-0 items-center justify-center rounded-full border border-[var(--accent-primary)]/30 bg-[var(--accent-soft)] font-bold text-[var(--accent-primary)]",
        sizeMap[size],
        className
      )}
    >
      {initials || "RA"}
    </div>
  );
}
