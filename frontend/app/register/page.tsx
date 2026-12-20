"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Sun, Moon } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { BrandLogo } from "@/components/BrandLogo";
import type { UserProfile } from "@/types";
import { Button, Card, Input } from "@/components/ui/primitives";

const registerSchema = z.object({
  full_name: z.string().min(2, "Full name is required"),
  email: z.string().email("Valid email required"),
  password: z.string().min(8, "Minimum 8 characters"),
  organization: z.string().optional(),
  professional_role: z.string().optional(),
});

type RegisterValues = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const { setAuth, pushToast, theme, toggleTheme } = useAppStore();
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { professional_role: "Architect / Civil Engineer" },
  });

  const onSubmit = async (values: RegisterValues) => {
    setSubmitting(true);
    try {
      const res = await apiFetch<{
        access_token: string;
        user: UserProfile;
      }>("/api/auth/register", {
        method: "POST",
        body: JSON.stringify(values),
      });
      setAuth(res.access_token, res.user);
      pushToast({
        title: "Account Created",
        description: "Welcome to RERA AUDITOR AI.",
        variant: "success",
      });
      router.push("/");
    } catch (err) {
      pushToast({
        title: "Registration Failed",
        description: err instanceof Error ? err.message : "Could not register",
        variant: "error",
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--bg-canvas)] px-4 py-8">
      <button
        onClick={toggleTheme}
        className="fixed right-4 top-4 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2 text-[var(--text-primary)] cursor-pointer"
        aria-label="Toggle theme"
      >
        {theme === "dark" ? (
          <Sun className="h-4 w-4 text-[var(--status-review)]" />
        ) : (
          <Moon className="h-4 w-4 text-[var(--accent-primary)]" />
        )}
      </button>

      <Card className="w-full max-w-md p-7">
        <div className="mb-5">
          <BrandLogo size={38} />
        </div>
        <div className="mb-5">
          <h1 className="text-xl font-bold tracking-tight">
            Create Auditor Account
          </h1>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Register to analyze CAD/BIM models and generate compliance audits
          </p>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-3.5">
          <div>
            <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
              Full Name
            </label>
            <Input placeholder="Er. Aarav Mehta" {...register("full_name")} />
            {errors.full_name && (
              <p className="mt-1 text-xs text-[var(--status-fail)]">
                {errors.full_name.message}
              </p>
            )}
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
              Email
            </label>
            <Input
              type="email"
              placeholder="aarav@engineering.in"
              {...register("email")}
            />
            {errors.email && (
              <p className="mt-1 text-xs text-[var(--status-fail)]">
                {errors.email.message}
              </p>
            )}
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
              Password (min 8 chars)
            </label>
            <Input
              type="password"
              placeholder="••••••••"
              {...register("password")}
            />
            {errors.password && (
              <p className="mt-1 text-xs text-[var(--status-fail)]">
                {errors.password.message}
              </p>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
                Organization
              </label>
              <Input
                placeholder="Urban Design Studio"
                {...register("organization")}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
                Professional Role
              </label>
              <Input
                placeholder="Structural / Civil Engineer"
                {...register("professional_role")}
              />
            </div>
          </div>

          <Button type="submit" disabled={submitting} className="mt-2 w-full">
            {submitting ? "Creating Account..." : "Register & Enter"}
          </Button>
        </form>

        <p className="mt-4 text-center text-xs text-[var(--text-secondary)]">
          Already registered?{" "}
          <Link
            href="/login"
            className="font-medium text-[var(--accent-primary)] hover:underline"
          >
            Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
