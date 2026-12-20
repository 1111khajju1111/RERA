"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { AuthLayout } from "@/components/AuthLayout";
import type { UserProfile } from "@/types";
import { Button, Field, Input } from "@/components/ui/primitives";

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
  const { setAuth, pushToast } = useAppStore();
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
    <AuthLayout
      title="Create your account"
      subtitle="Audit building plans against the rules for their location, with every result traced to its source."
      footer={
        <>
          Already registered?{" "}
          <Link href="/login" className="font-medium text-[var(--accent-primary)] hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-5" noValidate>
        <Field label="Full name" htmlFor="rg-name" required error={errors.full_name?.message}>
          <Input id="rg-name" autoComplete="name" placeholder="Er. Aarav Mehta" aria-invalid={Boolean(errors.full_name)} {...register("full_name")} />
        </Field>
        <Field label="Email" htmlFor="rg-email" required error={errors.email?.message}>
          <Input id="rg-email" type="email" autoComplete="email" placeholder="aarav@engineering.in" aria-invalid={Boolean(errors.email)} {...register("email")} />
        </Field>
        <Field label="Password" htmlFor="rg-pass" required error={errors.password?.message} description="At least 8 characters.">
          <Input id="rg-pass" type="password" autoComplete="new-password" placeholder="••••••••" aria-invalid={Boolean(errors.password)} {...register("password")} />
        </Field>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Organization" htmlFor="rg-org">
            <Input id="rg-org" placeholder="Urban Design Studio" {...register("organization")} />
          </Field>
          <Field label="Role" htmlFor="rg-role">
            <Input id="rg-role" placeholder="Structural / Civil Engineer" {...register("professional_role")} />
          </Field>
        </div>
        <Button type="submit" size="lg" loading={submitting} className="mt-1 w-full">
          {submitting ? "Creating Account..." : "Register & Enter"}
        </Button>
      </form>
    </AuthLayout>
  );
}
