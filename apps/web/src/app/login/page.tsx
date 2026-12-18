"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useApp } from "@/components/AppContext";
import { loginUser, registerCitizen } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const { lang, setUser } = useApp();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res =
        mode === "login"
          ? await loginUser(email, password)
          : await registerCitizen({
              email,
              password,
              full_name: fullName,
              preferred_language: lang,
            });
      setUser(res.user);
      if (res.user.role === "hospital_staff") {
        router.push("/hospital-portal");
      } else if (res.user.role === "admin") {
        router.push("/admin");
      } else {
        router.push("/");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4 text-slate-900">
      <div className="flex gap-2 border-b border-slate-200 pb-3">
        <button
          type="button"
          onClick={() => setMode("login")}
          className={`flex-1 py-2 rounded-md font-bold text-sm ${
            mode === "login" ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700"
          }`}
        >
          Sign In
        </button>
        <button
          type="button"
          onClick={() => setMode("register")}
          className={`flex-1 py-2 rounded-md font-bold text-sm ${
            mode === "register" ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700"
          }`}
        >
          Citizen Register
        </button>
      </div>

      <p className="text-xs text-slate-600">
        Emergency bite reporting, hospital search, and first-aid guidance do not require signing in. Sign in is only needed for Hospital Staff and Admin portals.
      </p>

      <form onSubmit={handleSubmit} className="space-y-3">
        {mode === "register" && (
          <div>
            <label htmlFor="full-name" className="block text-xs font-bold mb-1">
              Full Name
            </label>
            <input
              id="full-name"
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        )}
        <div>
          <label htmlFor="email" className="block text-xs font-bold mb-1">
            Email
          </label>
          <input
            id="email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="password" className="block text-xs font-bold mb-1">
            Password
          </label>
          <input
            id="password"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        {error && (
          <div role="alert" className="p-2.5 rounded bg-red-100 text-red-900 text-xs font-medium">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full py-2.5 rounded-lg bg-red-700 text-white font-bold hover:bg-red-800 disabled:opacity-60"
        >
          {loading ? "Signing in..." : mode === "login" ? "Sign In" : "Create Account"}
        </button>
      </form>

      {/* Seeded Demo Quick Fill */}
      <div className="border-t border-slate-200 pt-3 space-y-2">
        <div className="text-xs font-bold text-slate-600">Demo Seeded Accounts (Local Dev)</div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setEmail("staff.victoria@snakesense.org");
              setPassword("HospitalStaff!2026");
            }}
            className="px-2.5 py-1 rounded bg-slate-100 text-xs font-semibold hover:bg-slate-200"
          >
            Fill Hospital Staff
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setEmail("admin@snakesense.org");
              setPassword("SnakeSenseAdmin!2026");
            }}
            className="px-2.5 py-1 rounded bg-slate-100 text-xs font-semibold hover:bg-slate-200"
          >
            Fill Admin
          </button>
        </div>
      </div>
    </div>
  );
}
