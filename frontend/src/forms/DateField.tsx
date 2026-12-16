import { DatesProvider, DateInput, type DateInputProps } from '@mantine/dates';
import dayjs from 'dayjs';
import 'dayjs/locale/ar';
import '@mantine/dates/styles.css';
import { parseDigits } from '../format';

const SHOWN = 'DD/MM/YYYY';

/**
 * A date picker in Arabic, weeks starting on Saturday. Value in and out is the plain «YYYY-MM-DD» text the API uses;
 * typed dates are accepted with Arabic-Indic or Western digits (day/month/year).
 */
export function DateField(props: Omit<DateInputProps, 'valueFormat' | 'dateParser' | 'locale'>) {
  return (
    <DatesProvider settings={{ locale: 'ar', firstDayOfWeek: 6, weekendDays: [5, 6] }}>
      <DateInput
        valueFormat={SHOWN}
        dateParser={(text) => {
          const parsed = dayjs(parseDigits(text), SHOWN, true);
          return parsed.isValid() ? parsed.format('YYYY-MM-DD') : null;
        }}
        size="md"
        styles={{ input: { minBlockSize: 44 } }}
        inputMode="numeric"
        popoverProps={{ withinPortal: true }}
        {...props}
      />
    </DatesProvider>
  );
}
