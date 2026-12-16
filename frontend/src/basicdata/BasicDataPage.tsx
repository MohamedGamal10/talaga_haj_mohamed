import { Tabs } from '@mantine/core';
import { useSearchParams } from 'react-router';
import { BasicList } from './BasicList';
import { KINDS } from './kinds';

/** البيانات الأساسية: Sellers, Buyers and Potato types, one tab each (the tab is kept in the address as ?tab=). */
export default function BasicDataPage() {
  const [params, setParams] = useSearchParams();
  const current = KINDS.find((k) => k.kind === params.get('tab'))?.kind ?? KINDS[0]?.kind ?? 'seller';
  return (
    <Tabs value={current} onChange={(v) => { if (v) setParams({ tab: v }, { replace: true }); }} keepMounted={false}>
      <Tabs.List grow mb="md">
        {KINDS.map((k) => <Tabs.Tab key={k.kind} value={k.kind} style={{ minBlockSize: 44 }}>{k.tab}</Tabs.Tab>)}
      </Tabs.List>
      {KINDS.map((k) => <Tabs.Panel key={k.kind} value={k.kind}><BasicList kind={k} /></Tabs.Panel>)}
    </Tabs>
  );
}
