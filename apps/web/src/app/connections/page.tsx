import { Suspense } from 'react';
import AppLayout from '@/app/components/AppLayout';
import ConnectionsPage from '@/features/connections/ConnectionsPage';

export default function ConnectionsRoute() {
  return (
    <Suspense fallback={null}>
      <AppLayout activeRoute="/connections">
        <ConnectionsPage />
      </AppLayout>
    </Suspense>
  );
}
