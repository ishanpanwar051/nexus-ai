"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowRight } from "lucide-react";
import { api } from "@/lib/api";
import { Button, Card, Input } from "@/components/ui";

export default function RegisterPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [domain, setDomain] = useState("");
  const [adminName, setAdminName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPassword, setAdminPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      await api.registerTenant({
        name: name.trim(),
        slug: slug.toLowerCase().replace(/[^a-z0-9-]/g, "-"),
        primary_domain: domain.trim(),
        plan: "growth",
        admin_name: adminName.trim(),
        admin_email: adminEmail.trim(),
        admin_password: adminPassword,
      });

      await api.login({ email: adminEmail.trim(), password: adminPassword });
      router.push("/onboarding");
    } catch (err: any) {
      setError(err.message || "Unable to create store workspace. Please verify your details.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] flex flex-col justify-center items-center px-4 py-12">
      <div className="w-full max-w-lg space-y-6">
        <div className="text-center">
          <Link
            href="/"
            className="inline-flex h-11 w-11 rounded-xl bg-indigo-950 text-white items-center justify-center font-bold text-lg shadow-card mb-4"
          >
            N
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Create your store workspace
          </h1>
          <p className="mt-1.5 text-sm text-slate-600">
            Set up isolated AI support for your Shopify store in minutes
          </p>
        </div>

        <Card className="p-6 sm:p-8 shadow-elevated">
          {error && (
            <div className="mb-5 p-3.5 rounded-lg bg-rose-50 border border-rose-200 flex items-start gap-2.5 text-rose-700 text-xs">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleRegister} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Store Brand Name"
                required
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  if (!slug) {
                    setSlug(e.target.value.toLowerCase().replace(/\s+/g, "-"));
                  }
                }}
                placeholder="Velocita Bikes"
              />
              <Input
                label="Workspace URL Slug"
                required
                value={slug}
                onChange={(e) =>
                  setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "-"))
                }
                placeholder="velocita-bikes"
              />
            </div>

            <Input
              label="Primary Shopify Domain"
              required
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="velocita-bikes.myshopify.com"
              hint="You can connect live Shopify credentials or enable demo mode next."
            />

            <div className="pt-2 border-t border-slate-100 space-y-4">
              <Input
                label="Your Full Name"
                required
                value={adminName}
                onChange={(e) => setAdminName(e.target.value)}
                placeholder="Alex Morgan"
              />

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="Work Email"
                  type="email"
                  required
                  value={adminEmail}
                  onChange={(e) => setAdminEmail(e.target.value)}
                  placeholder="alex@velocitabikes.com"
                />
                <Input
                  label="Password"
                  type="password"
                  required
                  minLength={8}
                  value={adminPassword}
                  onChange={(e) => setAdminPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                />
              </div>
            </div>

            <Button type="submit" loading={loading} className="w-full h-10 mt-2">
              <span>{loading ? "Creating workspace..." : "Create Account & Continue"}</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </form>

          <div className="mt-6 pt-5 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
            <span>Already have an account?</span>
            <Link href="/login" className="text-blue-600 hover:text-blue-700 font-medium">
              Sign in instead →
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}
