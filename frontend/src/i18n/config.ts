/** Albanian first: shift leaders and the office read Albanian. */
export const locales = ['sq', 'en'] as const;
export type Locale = (typeof locales)[number];
export const defaultLocale: Locale = 'sq';

/**
 * The chosen language lives in a cookie, not the URL: the app sits behind a
 * login and links are not shared, so `/sq/...` paths would only add noise.
 */
export const LOCALE_COOKIE = 'NEXT_LOCALE';

export function toLocale(value: string | undefined): Locale {
  return locales.includes(value as Locale) ? (value as Locale) : defaultLocale;
}
