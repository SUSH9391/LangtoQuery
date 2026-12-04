import { Suspense } from 'react';
import AppLayout from '@/app/components/AppLayout';
import QueryHistoryPage from '@/features/history/QueryHistoryPage';

export default function HistoryRoute() {
  return (
    <Suspense fallback={null}>
      <AppLayout activeRoute="/history">
        <QueryHistoryPage />
      </AppLayout>
    </Suspense>
  );
}
