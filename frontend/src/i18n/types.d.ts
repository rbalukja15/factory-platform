import type { Locale } from './config';
import type messages from '../../messages/sq.json';

// Typed keys: a missing or misspelled message key fails the type check.
declare module 'next-intl' {
  interface AppConfig {
    Locale: Locale;
    Messages: typeof messages;
  }
}
