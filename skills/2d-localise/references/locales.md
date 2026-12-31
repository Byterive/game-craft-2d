# Languages the localisation kit knows

Generated from `locales.json` by `scripts/loc_check.py table`. Do not edit by hand.

Languages the localisation kit knows. header is the column name the kit writes for a Unity Localization CSV; Unity takes the column name from each Locale's Field Name in the CSV extension, so change it with --column if yours differs. rtl means written right to left. wide means each character takes about two Latin characters of width (W3C, Text size in translation). joins means letters change shape and join, which needs text shaping on screen.

| code | language | CSV column | script | right to left | wide | letters join |
|---|---|---|---|---|---|---|
| en | English | `English(en)` | Latin |  |  |  |
| fr | French | `French(fr)` | Latin |  |  |  |
| de | German | `German(de)` | Latin |  |  |  |
| es | Spanish | `Spanish(es)` | Latin |  |  |  |
| it | Italian | `Italian(it)` | Latin |  |  |  |
| pt-BR | Portuguese (Brazil) | `Portuguese (Brazil)(pt-BR)` | Latin |  |  |  |
| nl | Dutch | `Dutch(nl)` | Latin |  |  |  |
| sv | Swedish | `Swedish(sv)` | Latin |  |  |  |
| pl | Polish | `Polish(pl)` | Latin |  |  |  |
| tr | Turkish | `Turkish(tr)` | Latin |  |  |  |
| vi | Vietnamese | `Vietnamese(vi)` | Latin |  |  |  |
| id | Indonesian | `Indonesian(id)` | Latin |  |  |  |
| ru | Russian | `Russian(ru)` | Cyrillic |  |  |  |
| uk | Ukrainian | `Ukrainian(uk)` | Cyrillic |  |  |  |
| el | Greek | `Greek(el)` | Greek |  |  |  |
| ja | Japanese | `Japanese(ja)` | Japanese |  | yes |  |
| ko | Korean | `Korean(ko)` | Hangul |  | yes |  |
| zh-Hans | Chinese (Simplified) | `Chinese (Simplified)(zh-Hans)` | Han |  | yes |  |
| zh-Hant | Chinese (Traditional) | `Chinese (Traditional)(zh-Hant)` | Han |  | yes |  |
| th | Thai | `Thai(th)` | Thai |  |  |  |
| hi | Hindi | `Hindi(hi)` | Devanagari |  |  |  |
| ar | Arabic | `Arabic(ar)` | Arabic | yes |  | yes |
| fa | Persian | `Persian(fa)` | Arabic | yes |  | yes |
| ur | Urdu | `Urdu(ur)` | Arabic | yes |  | yes |
| he | Hebrew | `Hebrew(he)` | Hebrew | yes |  |  |

## Text growth in translation

How much longer text gets when English is translated into European languages, from IBM's guidelines as quoted by the W3C. factor is the top of each range, as a multiple of the English length.

| English length | growth | factor used |
|---|---|---|
| up to 10 characters | 200 to 300% | 3.0 |
| 11 to 20 characters | 180 to 200% | 2.0 |
| 21 to 30 characters | 160 to 180% | 1.8 |
| 31 to 50 characters | 140 to 160% | 1.6 |
| 51 to 70 characters | 151 to 170% | 1.7 |
| over 70 characters | 130% | 1.3 |

Source: [W3C, Text size in translation](https://www.w3.org/International/articles/article-text-size/index.en), checked 2026-12-31.
