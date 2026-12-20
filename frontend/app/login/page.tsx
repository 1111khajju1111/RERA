"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Lock, Mail } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { AuthLayout } from "@/components/AuthLayout";
import type { UserProfile } from "@/types";
import { Button, Field, Input } from "@/components/ui/primitives";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginValues = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const router = useRouter();
  const { setAuth, pushToast } = useAppStore();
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
    <AuthLayout
      title="Sign in to RERA Auditor AI"
      subtitle="Your building plans, rule checks and reports, all in one place."
      footer={
        <>
          New here?{" "}
          <Link href="/register" className="font-medium text-[var(--accent-primary)] hover:underline">
            Create account
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-5" noValidate>
        <Field label="Work Email" htmlFor="login-email" error={errors.email?.message}>
          <div className="relative">
            <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
            <Input
              id="login-email"
              type="email"
              autoComplete="email"
              placeholder="architect@firm.com"
              className="h-11 pl-10"
              aria-invalid={Boolean(errors.email)}
              {...register("email")}
            />
          </div>
        </Field>

        <Field label="Password" htmlFor="login-password" error={errors.password?.message}>
          <div className="relative">
            <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
            <Input
              id="login-password"
              type="password"
              autoComplete="current-password"
              placeholder="••••••••"
              className="h-11 pl-10"
              aria-invalid={Boolean(errors.password)}
              {...register("password")}
            />
          </div>
        </Field>

        <Button type="submit" size="lg" loading={submitting} className="mt-1 w-full">
          {submitting ? "Signing in..." : "Sign In"}
        </Button>
      </form>

      <div className="mt-5 text-center">
        <button
          type="button"
          onClick={() => setForgotOpen(!forgotOpen)}
          className="cursor-pointer text-[13px] font-medium text-[var(--accent-primary)] hover:underline"
          aria-expanded={forgotOpen}
        >
          Forgot password?
        </button>
      </div>

      {forgotOpen && (
        <form onSubmit={handleForgotPassword} className="mt-5 flex flex-col gap-3 border-t border-[var(--border-subtle)] pt-5">
          <Field label="Reset your password" htmlFor="forgot-email" description="We will create a reset token for this account.">
            <Input
              id="forgot-email"
              type="email"
              required
              placeholder="Enter registered email"
              value={forgotEmail}
              onChange={(e) => setForgotEmail(e.target.value)}
            />
          </Field>
          <Button type="submit" variant="secondary" className="self-start">
            Generate Reset Token
          </Button>
          {resetInfo && <p className="break-all rounded-[12px] bg-[var(--status-pass-bg)] px-3.5 py-2.5 text-xs text-[var(--status-pass)]">{resetInfo}</p>}
        </form>
      )}
    </AuthLayout>
  );
}
