"use client";

import React, { useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { Skeleton } from "@/components/ui/primitives";

export function ProtectedImage({
  path,
  alt,
  className,
}: {
  path: string;
  alt: string;
  className?: string;
}) {
  const token = useAppStore((s) => s.token);
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    setFailed(false);
    setSrc(null);

    fetch(`${API_BASE_URL}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
      .then((res) => {
        if (!res.ok) throw new Error("Image fetch failed");
        return res.blob();
      })
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (active) setFailed(true);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [path, token]);

  if (failed) {
    return (
      <div className="surface-panel flex h-48 items-center justify-center text-xs text-[var(--text-secondary)]">
        Image preview unavailable
      </div>
    );
  }
  if (!src) {
    return <Skeleton className="h-48 w-full" />;
  }
  return <img src={src} alt={alt} className={className} />;
}
