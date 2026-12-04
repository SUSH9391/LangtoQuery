'use client';

import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { FormEvent, useEffect, useState } from 'react';
import {
  ArrowRight,
  DatabaseZap,
  Eye,
  EyeOff,
  LoaderCircle,
  Lock,
  Mail,
  ShieldCheck,
} from 'lucide-react';
import InlineAlert from '@/app/components/InlineAlert';
import { api, ApiError, hasStoredToken } from '@/lib/api';

interface AuthFormProps {
  mode: 'login' | 'register';
}

function safeNextPath(raw: string | null): string {
  if (!raw || !raw.startsWith('/') || raw.startsWith('//')) return '/connections';
  if (raw === '/login' || raw.startsWith('/login?') || raw === '/register' || raw.startsWith('/register?')) {
    return '/connections';
  }
  return raw;
}

export default function AuthForm({ mode }: AuthFormProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const isRegister = mode === 'register';
  const rawNext = searchParams.get('next');
  const nextPath = safeNextPath(rawNext);
  const nextQuery = rawNext && nextPath !== '/connections' ? `?next=${encodeURIComponent(nextPath)}` : '';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (hasStoredToken()) {
      router.replace(nextPath);
    }
  }, [nextPath, router]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');

    const normalizedEmail = email.trim();
    if (!normalizedEmail) {
      setError('Please enter your email address.');
      return;
    }
    if (isRegister && password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    if (isRegister && password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setBusy(true);
    try {
      if (isRegister) {
        await api.register(normalizedEmail, password);
      } else {
        await api.login(normalizedEmail, password);
      }
      router.replace(nextPath);
    } catch (authError) {
      setError(
        authError instanceof ApiError
          ? authError.message
          : isRegister
            ? 'Could not create your account.'
            : 'Could not sign in.'
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="relative flex min-h-screen flex-col justify-center bg-[#06080d] px-4 py-12 text-slate-100 sm:px-6">
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-x-0 top-0 h-96 bg-[radial-gradient(ellipse_at_top,rgba(99,102,241,0.16),transparent_70%)]"
      />

      <div className="relative z-10 mx-auto w-full max-w-md">
        <Link
          href="/"
          className="mx-auto flex w-fit items-center gap-3 text-white transition hover:opacity-90"
        >
          <span className="grid h-10 w-10 place-items-center rounded-xl border border-indigo-400/25 bg-gradient-to-br from-indigo-500/25 to-slate-900 text-indigo-300 shadow-sm">
            <DatabaseZap className="h-5 w-5" />
          </span>
          <span>
            <span className="block text-base font-bold tracking-tight">LangtoQuery</span>
            <span className="block text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
              Ask questions, not SQL
            </span>
          </span>
        </Link>

        <div className="mt-8 rounded-2xl border border-white/10 bg-[#0c1018] p-6 shadow-2xl shadow-black/40 sm:p-8">
          <div className="text-center">
            <h1 className="text-2xl font-bold tracking-tight text-white">
              {isRegister ? 'Create your free account' : 'Welcome back'}
            </h1>
            <p className="mt-2 text-sm text-slate-400">
              {isRegister
                ? 'Connect your read-only PostgreSQL database in under 60 seconds.'
                : 'Sign in to access your saved connections, SQL drafts, and history.'}
            </p>
          </div>

          {error && (
            <div className="mt-6">
              <InlineAlert kind="error">{error}</InlineAlert>
            </div>
          )}

          <form onSubmit={onSubmit} className="mt-6 space-y-5">
            <label className="block">
              <span className="text-sm font-bold text-slate-200">Email address</span>
              <div className="relative mt-2">
                <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <input
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="you@company.com"
                  className="input pl-10"
                />
              </div>
            </label>

            <label className="block">
              <span className="text-sm font-bold text-slate-200">Password</span>
              <div className="relative mt-2">
                <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  minLength={isRegister ? 8 : 1}
                  autoComplete={isRegister ? 'new-password' : 'current-password'}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder={isRegister ? 'At least 8 characters' : 'Enter your password'}
                  className="input pl-10 pr-11"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((current) => !current)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-2.5 top-1/2 grid h-8 w-8 -translate-y-1/2 place-items-center rounded-lg text-slate-400 transition hover:bg-white/10 hover:text-slate-200"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </label>

            {isRegister && (
              <label className="block">
                <span className="text-sm font-bold text-slate-200">Confirm password</span>
                <div className="relative mt-2">
                  <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    minLength={8}
                    autoComplete="new-password"
                    value={confirmPassword}
                    onChange={(event) => setConfirmPassword(event.target.value)}
                    placeholder="Re-enter your password"
                    className="input pl-10"
                  />
                </div>
              </label>
            )}

            <button
              type="submit"
              disabled={busy}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-500 px-4 py-3 text-sm font-bold text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-400 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {busy ? (
                <LoaderCircle className="h-4 w-4 animate-spin" />
              ) : (
                <ArrowRight className="h-4 w-4" />
              )}
              {busy
                ? isRegister
                  ? 'Creating account…'
                  : 'Signing in…'
                : isRegister
                  ? 'Create account & open workspace'
                  : 'Sign in to workspace'}
            </button>
          </form>

          <div className="mt-6 border-t border-white/10 pt-5 text-center text-sm text-slate-400">
            {isRegister ? (
              <>
                Already have an account?{' '}
                <Link
                  href={`/login${nextQuery}`}
                  className="font-bold text-indigo-400 hover:text-indigo-300"
                >
                  Sign in
                </Link>
              </>
            ) : (
              <>
                New to LangtoQuery?{' '}
                <Link
                  href={`/register${nextQuery}`}
                  className="font-bold text-indigo-400 hover:text-indigo-300"
                >
                  Create a free account
                </Link>
              </>
            )}
          </div>
        </div>

        <p className="mt-6 flex items-center justify-center gap-2 text-xs text-slate-500">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          Read-only SQL validation · Encrypted database credentials
        </p>
      </div>
    </div>
  );
}
