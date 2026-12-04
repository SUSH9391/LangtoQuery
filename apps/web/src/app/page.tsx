'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  Code2,
  DatabaseZap,
  GitFork,
  History,
  KeyRound,
  Lock,
  Play,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { hasStoredToken } from '@/lib/api';

const features = [
  {
    icon: ShieldCheck,
    title: 'Read-only by architecture',
    description:
      'Every generated query is AST-parsed with sqlglot and executed inside a strict read-only transaction with statement timeouts.',
  },
  {
    icon: KeyRound,
    title: 'Zero-trust credential vault',
    description:
      'PostgreSQL passwords are Fernet-encrypted at rest, never returned by the API, and never sent to the LLM.',
  },
  {
    icon: Sparkles,
    title: 'Schema-grounded SQL',
    description:
      'Automatic catalog introspection grounds every table, column, and foreign key so the model stops hallucinating columns.',
  },
  {
    icon: History,
    title: 'Human-in-the-loop approval',
    description:
      'Review the generated SQL, plain-English explanation, and confidence score before clicking Run query. Export CSV in one click.',
  },
];

export default function LandingPage() {
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    setSignedIn(hasStoredToken());
  }, []);

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#06080d] text-slate-100">
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-x-0 top-0 h-[520px] bg-[radial-gradient(ellipse_at_top,rgba(99,102,241,0.2),transparent_70%)]"
      />

      <header className="sticky top-0 z-40 border-b border-white/10 bg-[#080b12]/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-xl border border-indigo-400/25 bg-gradient-to-br from-indigo-500/25 to-slate-900 text-indigo-300 shadow-sm">
              <DatabaseZap className="h-[18px] w-[18px]" />
            </span>
            <span>
              <span className="block text-sm font-bold tracking-tight text-white">LangtoQuery</span>
              <span className="block text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                Open source
              </span>
            </span>
          </Link>

          <div className="flex items-center gap-3">
            <a
              href="https://github.com/SUSH9391/LangtoQuery"
              target="_blank"
              rel="noreferrer"
              className="hidden items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold text-slate-400 transition hover:bg-white/[0.06] hover:text-white sm:flex"
            >
              <GitFork className="h-4 w-4" />
              GitHub
            </a>
            {signedIn ? (
              <Link
                href="/connections"
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-4 py-2 text-sm font-bold text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-400"
              >
                Open workspace <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  className="rounded-xl px-4 py-2 text-sm font-semibold text-slate-300 transition hover:bg-white/[0.06] hover:text-white"
                >
                  Sign in
                </Link>
                <Link
                  href="/register"
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-4 py-2 text-sm font-bold text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-400"
                >
                  Get started free <ArrowRight className="h-4 w-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="relative z-10">
        <section className="mx-auto max-w-7xl px-4 pb-16 pt-16 sm:px-6 lg:px-8 lg:pt-24">
          <div className="grid items-center gap-12 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
            <div>
              <span className="inline-flex items-center gap-2 rounded-full border border-indigo-400/25 bg-indigo-500/10 px-3.5 py-1.5 text-xs font-bold uppercase tracking-[0.16em] text-indigo-300">
                <Sparkles className="h-3.5 w-3.5" /> Natural Language to Safe PostgreSQL
              </span>
              <h1 className="mt-6 text-4xl font-bold tracking-[-0.04em] text-white sm:text-5xl lg:text-6xl">
                Ask your database anything.{' '}
                <span className="bg-gradient-to-r from-indigo-400 via-violet-300 to-emerald-300 bg-clip-text text-transparent">
                  Never write blind SQL.
                </span>
              </h1>
              <p className="mt-6 max-w-xl text-lg leading-8 text-slate-400">
                Connect your PostgreSQL database with a read-only user, ask business questions in
                plain English, inspect the validated SQL draft, and export results in seconds.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-4">
                <Link
                  href={signedIn ? '/connections' : '/register'}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-6 py-3.5 text-sm font-bold text-white shadow-xl shadow-indigo-500/25 transition hover:bg-indigo-400"
                >
                  {signedIn ? 'Go to your workspace' : 'Create free account'}
                  <ArrowRight className="h-4 w-4" />
                </Link>
                {!signedIn && (
                  <Link href="/login" className="button-secondary px-6 py-3.5">
                    Sign in to existing account
                  </Link>
                )}
              </div>

              <div className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-xs font-semibold text-slate-400">
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" /> No credit card required
                </span>
                <span className="flex items-center gap-1.5">
                  <Lock className="h-4 w-4 text-emerald-400" /> Fernet-encrypted credentials
                </span>
                <span className="flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-emerald-400" /> Strict read-only guardrails
                </span>
              </div>
            </div>

            <div className="overflow-hidden rounded-2xl border border-white/10 bg-[#0c1018] shadow-2xl shadow-black/50">
              <div className="flex items-center justify-between border-b border-white/10 px-5 py-3.5">
                <div className="flex items-center gap-2 text-xs font-bold text-slate-300">
                  <Code2 className="h-4 w-4 text-indigo-400" /> Live Query Preview
                </div>
                <span className="rounded-full border border-emerald-500/20 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-bold text-emerald-300">
                  AST Validated · Read-Only
                </span>
              </div>
              <div className="border-b border-white/10 bg-white/[0.02] px-5 py-4">
                <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-slate-500">
                  Business question
                </p>
                <p className="mt-1.5 text-sm font-medium text-white">
                  “Show top 5 customers by total revenue over the last 30 days.”
                </p>
              </div>
              <pre className="overflow-x-auto bg-[#05070b] p-5 text-xs leading-6 text-indigo-200">
                {`SELECT
  c.company_name,
  COUNT(o.id) AS order_count,
  ROUND(SUM(o.total_cents) / 100.0, 2) AS revenue_usd
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.created_at >= NOW() - INTERVAL '30 days'
GROUP BY c.id, c.company_name
ORDER BY revenue_usd DESC
LIMIT 5;`}
              </pre>
              <div className="flex items-center justify-between border-t border-white/10 px-5 py-3.5 text-xs text-slate-400">
                <span>96% confidence · 14 ms</span>
                <span className="inline-flex items-center gap-1.5 font-bold text-emerald-300">
                  <Play className="h-3.5 w-3.5" /> Approved execution
                </span>
              </div>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-indigo-400">
              Why LangtoQuery
            </p>
            <h2 className="mt-3 text-3xl font-bold tracking-tight text-white">
              Built for teams who care about database safety.
            </h2>
          </div>

          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {features.map((feature) => (
              <div
                key={feature.title}
                className="rounded-2xl border border-white/10 bg-[#0c1018] p-6 shadow-xl shadow-black/25"
              >
                <span className="grid h-10 w-10 place-items-center rounded-xl border border-indigo-400/20 bg-indigo-500/15 text-indigo-300">
                  <feature.icon className="h-5 w-5" />
                </span>
                <h3 className="mt-5 font-bold text-white">{feature.title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-400">{feature.description}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 pb-24 pt-8 sm:px-6 lg:px-8">
          <div className="flex flex-col items-start justify-between gap-6 rounded-3xl border border-indigo-500/25 bg-gradient-to-r from-indigo-950/50 via-[#0c1018] to-[#0c1018] p-8 shadow-2xl shadow-black/40 sm:p-12 lg:flex-row lg:items-center">
            <div className="max-w-xl">
              <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
                Ready to turn questions into verified SQL?
              </h2>
              <p className="mt-3 text-sm leading-6 text-slate-300">
                Create an account to save your PostgreSQL connections, review AI-generated SQL
                drafts, and track every execution in your private history.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link
                href={signedIn ? '/connections' : '/register'}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-6 py-3.5 text-sm font-bold text-white shadow-lg shadow-indigo-500/25 transition hover:bg-indigo-400"
              >
                {signedIn ? 'Open workspace' : 'Start free now'} <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
