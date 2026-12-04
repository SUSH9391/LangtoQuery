'use client';

import type { ReactNode } from 'react';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  DatabaseZap,
  GitFork,
  History,
  LoaderCircle,
  LogOut,
  PlugZap,
  Sparkles,
} from 'lucide-react';
import { api, ApiError, hasStoredToken } from '@/lib/api';

const navigation = [
  { label: 'Connections', href: '/connections', icon: PlugZap },
  { label: 'Query', href: '/query', icon: Sparkles },
  { label: 'History', href: '/history', icon: History },
];

interface AppLayoutProps {
  children: ReactNode;
  activeRoute: '/connections' | '/query' | '/history';
}

export default function AppLayout({ children, activeRoute }: AppLayoutProps) {
  const router = useRouter();
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [userEmail, setUserEmail] = useState('');

  useEffect(() => {
    let cancelled = false;
    async function verifySession() {
      if (!hasStoredToken()) {
        router.replace('/login');
        return;
      }
      try {
        const profile = await api.me();
        if (!cancelled) {
          setUserEmail(profile.email);
          setCheckingAuth(false);
        }
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          api.logout();
          router.replace('/login');
          return;
        }
        if (!cancelled) {
          setCheckingAuth(false);
        }
      }
    }
    void verifySession();
    return () => {
      cancelled = true;
    };
  }, [router]);

  function handleLogout() {
    api.logout();
    router.replace('/login');
  }

  return (
    <div className="relative min-h-screen bg-[#06080d] text-slate-100">
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-x-0 top-0 h-96 bg-[radial-gradient(ellipse_at_top,rgba(99,102,241,0.14),transparent_70%)]"
      />
      <header className="sticky top-0 z-40 border-b border-white/10 bg-[#080b12]/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link
            href="/connections"
            className="flex items-center gap-3"
            aria-label="LangtoQuery home"
          >
            <span className="grid h-9 w-9 place-items-center rounded-xl border border-indigo-400/25 bg-gradient-to-br from-indigo-500/25 to-slate-900 text-indigo-300 shadow-sm">
              <DatabaseZap className="h-[18px] w-[18px]" />
            </span>
            <span className="hidden min-[440px]:block">
              <span className="block text-sm font-bold tracking-tight text-white">LangtoQuery</span>
              <span className="block text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                Open source
              </span>
            </span>
          </Link>

          <nav
            className="flex items-center rounded-xl border border-white/[0.08] bg-white/[0.03] p-1"
            aria-label="Primary navigation"
          >
            {navigation.map((item) => {
              const active = activeRoute === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? 'page' : undefined}
                  className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition sm:px-4 ${
                    active
                      ? 'bg-white/10 text-white shadow-sm'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <item.icon className="h-4 w-4" />
                  <span className="hidden sm:inline">{item.label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            {userEmail && (
              <span className="hidden max-w-[180px] truncate rounded-lg border border-white/[0.08] bg-white/[0.03] px-3 py-1.5 text-xs font-medium text-slate-300 lg:inline-block">
                {userEmail}
              </span>
            )}
            <a
              href="https://github.com/SUSH9391/LangtoQuery"
              target="_blank"
              rel="noreferrer"
              className="hidden items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold text-slate-400 transition hover:bg-white/[0.06] hover:text-white md:flex"
            >
              <GitFork className="h-4 w-4" />
              <span className="hidden xl:inline">GitHub</span>
            </a>
            <button
              type="button"
              onClick={handleLogout}
              aria-label="Sign out"
              className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold text-slate-400 transition hover:bg-white/[0.06] hover:text-white"
            >
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>
      </header>
      <main className="relative z-10">
        {checkingAuth ? (
          <div className="flex min-h-[60vh] items-center justify-center text-sm text-slate-400">
            <LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> Checking session…
          </div>
        ) : (
          children
        )}
      </main>
    </div>
  );
}
