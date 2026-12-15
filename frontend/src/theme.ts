import { createTheme, type MantineColorsTuple } from '@mantine/core';

// From design-system/alomda/MASTER.md, "Mantine theme mapping". Keep in step with tokens.css.
const slate: MantineColorsTuple = ['#F8FAFC', '#F1F5F9', '#E2E8F0', '#CBD5E1', '#94A3B8', '#64748B', '#475569', '#334155', '#1E293B', '#0F172A'];
const stock: MantineColorsTuple = ['#ECFDF5', '#D1FAE5', '#A7F3D0', '#6EE7B7', '#34D399', '#10B981', '#059669', '#047857', '#065F46', '#064E3B'];
const amber: MantineColorsTuple = ['#FFFBEB', '#FEF3C7', '#FDE68A', '#FCD34D', '#FBBF24', '#F59E0B', '#D97706', '#B45309', '#92400E', '#78350F'];
const blue: MantineColorsTuple = ['#EFF6FF', '#DBEAFE', '#BFDBFE', '#93C5FD', '#60A5FA', '#3B82F6', '#2563EB', '#1D4ED8', '#1E40AF', '#1E3A8A'];
const violet: MantineColorsTuple = ['#F5F3FF', '#EDE9FE', '#DDD6FE', '#C4B5FD', '#A78BFA', '#8B5CF6', '#7C3AED', '#6D28D9', '#5B21B6', '#4C1D95'];
const red: MantineColorsTuple = ['#FEF2F2', '#FEE2E2', '#FECACA', '#FCA5A5', '#F87171', '#EF4444', '#DC2626', '#B91C1C', '#991B1B', '#7F1D1D'];

const FONT = 'Cairo Variable, Cairo, "Segoe UI", Tahoma, Arial, sans-serif';
const TOUCH = { minBlockSize: 44 } as const; // MASTER.md: every control is at least 44 px tall

export const theme = createTheme({
  fontFamily: FONT,
  headings: { fontFamily: FONT, fontWeight: '700' },
  colors: { slate, stock, amber, blue, violet, red },
  primaryColor: 'stock',
  primaryShade: 7,
  black: '#0F172A',
  defaultRadius: 'md',
  radius: { xs: '2px', sm: '4px', md: '8px', lg: '12px', xl: '16px' },
  spacing: { xs: '4px', sm: '8px', md: '16px', lg: '24px', xl: '32px' },
  breakpoints: { xs: '23.4375em', sm: '48em', md: '64em', lg: '75em', xl: '85.375em' }, // 375, 768, 1024, 1200, 1366
  respectReducedMotion: true,
  cursorType: 'pointer',
  components: {
    Button: { defaultProps: { size: 'md' }, styles: { root: TOUCH } },
    TextInput: { defaultProps: { size: 'md' } },
    PasswordInput: { defaultProps: { size: 'md' } },
    NumberInput: { defaultProps: { size: 'md', inputMode: 'decimal' } },
    Select: { defaultProps: { size: 'md', searchable: true } },
    ActionIcon: { defaultProps: { size: 44 } },
    Checkbox: { defaultProps: { size: 'md' }, styles: { root: TOUCH, label: { paddingBlock: 10 } } },
    Modal: { defaultProps: { radius: 'lg', overlayProps: { backgroundOpacity: 0.5, blur: 0 } } },
  },
});
