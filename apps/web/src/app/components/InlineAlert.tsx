import { AlertCircle, CheckCircle2, Info } from 'lucide-react';

type AlertKind = 'error' | 'success' | 'info';

const styles: Record<AlertKind, string> = {
  error: 'border-red-500/30 bg-red-500/10 text-red-200',
  success: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200',
  info: 'border-indigo-500/30 bg-indigo-500/10 text-indigo-200',
};

export default function InlineAlert({
  kind = 'info',
  children,
}: {
  kind?: AlertKind;
  children: React.ReactNode;
}) {
  const Icon = kind === 'error' ? AlertCircle : kind === 'success' ? CheckCircle2 : Info;
  return (
    <div
      role={kind === 'error' ? 'alert' : 'status'}
      className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm leading-6 ${styles[kind]}`}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div>{children}</div>
    </div>
  );
}
