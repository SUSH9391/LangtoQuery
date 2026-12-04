import { Suspense } from 'react';
import AppLayout from '@/app/components/AppLayout';
import QueryWorkspace from '@/features/query/QueryWorkspace';

export default function QueryRoute() {
  return (
    <Suspense fallback={null}>
      <AppLayout activeRoute="/query">
        <QueryWorkspace />
      </AppLayout>
    </Suspense>
  );
}
