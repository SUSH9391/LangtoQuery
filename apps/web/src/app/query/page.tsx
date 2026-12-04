import { Suspense } from 'react';
import AppLayout from '@/app/components/AppLayout';
import QueryWorkspace from '@/features/query/QueryWorkspace';

export default function QueryRoute() {
  return (
    <AppLayout activeRoute="/query">
      <Suspense fallback={null}>
        <QueryWorkspace />
      </Suspense>
    </AppLayout>
  );
}
