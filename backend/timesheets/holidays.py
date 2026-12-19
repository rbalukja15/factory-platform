"""The public holidays of Albania for a year, as a starting list for the admin to confirm.

Fixed days come from the law; the two Easters are computed. The two Eids follow
the moon and are announced by the Muslim Community of Albania, so they are
listed by hand for the years we know and left out for any other year.
"""

import datetime

FIXED = (
    (1, 1, "Viti i Ri"),
    (1, 2, "Pushim pas Vitit të Ri"),
    (3, 14, "Dita e Verës"),
    (3, 22, "Dita e Sulltan Nevruzit"),
    (5, 1, "Dita Ndërkombëtare e Punëtorëve"),
    (9, 5, "Dita e Shenjtërimit të Nënë Terezës"),
    (11, 22, "Dita e Alfabetit"),
    (11, 28, "Dita e Pavarësisë"),
    (11, 29, "Dita e Çlirimit"),
    (12, 8, "Dita Kombëtare e Rinisë"),
    (12, 25, "Krishtlindjet"),
)

# (Fitër Bajrami, Kurban Bajrami). 2027 is from the Bank of Albania calendar (it may still
# change with the moon); 2026 is approximate. Confirm with the accountant each year.
EID = {
    2026: (datetime.date(2026, 3, 20), datetime.date(2026, 5, 27)),
    2027: (datetime.date(2027, 3, 9), datetime.date(2027, 5, 16)),
}


def western_easter(year: int) -> datetime.date:
    """Gregorian Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month, day = divmod(h + l_ - 7 * m + 114, 31)
    return datetime.date(year, month, day + 1)


def orthodox_easter(year: int) -> datetime.date:
    """Orthodox Easter Sunday on the Gregorian calendar (Meeus' Julian algorithm, 1900-2099)."""
    a, b, c = year % 4, year % 7, year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month, day = divmod(d + e + 114, 31)
    return datetime.date(year, month, day + 1) + datetime.timedelta(days=13)


def standard_holidays(year: int) -> list[tuple[datetime.date, str]]:
    """Date and Albanian name of each public holiday, in date order."""
    days = {datetime.date(year, m, d): name for m, d, name in FIXED}
    days[western_easter(year)] = "Pashkët Katolike"
    days[orthodox_easter(year)] = "Pashkët Ortodokse"
    if year in EID:
        days[EID[year][0]] = "Fitër Bajrami"
        days[EID[year][1]] = "Kurban Bajrami"
    return sorted(days.items())
