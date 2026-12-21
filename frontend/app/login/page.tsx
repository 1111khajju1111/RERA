"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Lock, Mail, Sun, Moon, ShieldCheck, Layers, Box } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { BrandLogo } from "@/components/BrandLogo";
import type { UserProfile } from "@/types";
import { Button, Card, Input } from "@/components/ui/primitives";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginValues = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const router = useRouter();
  const { setAuth, pushToast, theme, toggleTheme } = useAppStore();
  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotEmail, setForgotEmail] = useState("");
  const [resetInfo, setResetInfo] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginValues) => {
    setSubmitting(true);
    try {
      const res = await apiFetch<{
        access_token: string;
        user: UserProfile;
      }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify(values),
      });
      setAuth(res.access_token, res.user);
      pushToast({
        title: "Welcome back",
        description: `Signed in as ${res.user.full_name}`,
        variant: "success",
      });
      router.push("/");
    } catch (err) {
      pushToast({
        title: "Authentication Failed",
        description: err instanceof Error ? err.message : "Invalid credentials",
        variant: "error",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgotPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch<{
        message: string;
        development_reset_token?: string;
      }>("/api/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email: forgotEmail }),
      });
      setResetInfo(
        res.development_reset_token
          ? `${res.message} Dev Token: ${res.development_reset_token}`
          : res.message
      );
    } catch (err) {
      pushToast({
        title: "Reset request failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    }
  };

  return (
    <div className="flex min-h-screen bg-[var(--bg-canvas)]">
      {/* Left Brand Showcase on Desktop */}
      <div className="hidden w-[44%] flex-col justify-between border-r border-[var(--border-subtle)] bg-[#080808] p-10 text-white lg:flex">
        <BrandLogo variant="dark" size={40} subtitle="Automated Building Compliance Platform" />

        <div className="space-y-6">
          <h1 className="text-3xl font-bold leading-tight tracking-tight">
            Intelligent Compliance Auditing for{" "}
            <span className="text-[var(--accent-primary)]">CAD &amp; BIM Models</span>
          </h1>
          <p className="max-w-md text-sm text-[#BDBDBD]">
            Parse DXF, PDF, and IFC plans deterministically, inspect 3D
            extrusions, verify UDCPR &amp; RERA statutory rules, and generate
            traceable engineering audit reports.
          </p>
          <div className="space-y-3 pt-2 text-xs text-[#BDBDBD]">
            <div className="flex items-center gap-3">
              <Layers className="h-4 w-4 text-[var(--accent-primary)]" />
              <span>Real CAD layer extraction &amp; Shapely setback geometry</span>
            </div>
            <div className="flex items-center gap-3">
              <Box className="h-4 w-4 text-[var(--accent-primary)]" />
              <span>Interactive 3D cutaway &amp; first-person architectural walk</span>
            </div>
            <div className="flex items-center gap-3">
              <ShieldCheck className="h-4 w-4 text-[var(--status-pass)]" />
              <span>Deterministic rule engine + RAG regulatory citations</span>
            </div>
          </div>
        </div>

        <div className="text-xs text-[#BDBDBD]">
          RERA AUDITOR AI • Engineering Decision-Support Suite
        </div>
      </div>

      {/* Right Auth Form */}
      <div className="relative flex flex-1 items-center justify-center px-4 py-10">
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
          <div className="mb-6 lg:hidden">
            <BrandLogo size={36} />
          </div>
          <div className="mb-6">
            <h2 className="text-xl font-bold tracking-tight">Sign in</h2>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Access your engineering projects and compliance workspaces
            </p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]">
                Work Email
              </label>
              <div className="relative">
                <Mail className="absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
                <Input
                  type="email"
                  placeholder="architect@firm.com"
                  className="pl-9"
                  {...register("email")}
                />
              </div>
              {errors.email && (
                <p className="mt-1 text-xs text-[var(--status-fail)]">
                  {errors.email.message}
                </p>
              )}
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]">
                Password
              </label>
              <div className="relative">
                <Lock className="absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
                <Input
                  type="password"
                  placeholder="••••••••"
                  className="pl-9"
                  {...register("password")}
                />
              </div>
              {errors.password && (
                <p className="mt-1 text-xs text-[var(--status-fail)]">
                  {errors.password.message}
                </p>
              )}
            </div>

            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? "Signing in..." : "Sign In"}
            </Button>
          </form>

          <div className="mt-5 flex items-center justify-between text-xs">
            <button
              type="button"
              onClick={() => setForgotOpen(!forgotOpen)}
              className="font-medium text-[var(--accent-primary)] hover:underline cursor-pointer"
            >
              Forgot password?
            </button>
            <Link
              href="/register"
              className="text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              Create account →
            </Link>
          </div>

          {forgotOpen && (
            <form
              onSubmit={handleForgotPassword}
              className="mt-4 space-y-2 border-t border-[var(--border-subtle)] pt-4"
            >
              <p className="text-xs font-medium">Reset Password Request</p>
              <Input
                type="email"
                required
                placeholder="Enter registered email"
                value={forgotEmail}
                onChange={(e) => setForgotEmail(e.target.value)}
              />
              <Button type="submit" variant="secondary" size="sm">
                Generate Reset Token
              </Button>
              {resetInfo && (
                <p className="break-all text-xs text-[var(--status-pass)]">{resetInfo}</p>
              )}
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}
