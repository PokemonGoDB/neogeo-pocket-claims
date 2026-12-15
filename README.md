# Neo Geo Pocket translations in progress

Who is translating which **Neo Geo Pocket** or **Neo Geo Pocket Color** game right now, so two of us do not spend
weeks (and a lot of AI usage) on the same game. Check here before starting a game; put your name on it when you
start; record your patch when you release it, or take your name off if you give up.

The same list, with filters and every game's English status, is at
[swanrevival.com/neogeo-pocket](https://swanrevival.com/neogeo-pocket/). It reads this repository, so a change here shows
there within ten minutes.

## In progress

<!-- board:start -->
_Nobody has claimed a game yet._

Of the 82 officially released games on the list: 14 have no English patch, 0 only an unfinished one, 21 have a complete English patch, and 47 were officially released in English.
<!-- board:end -->

The table is redrawn about a minute after every change to [`claims.json`](claims.json) or
[`titles.json`](titles.json).

## The games

[`titles.json`](titles.json) lists every officially released retail Neo Geo Pocket (9) and Neo Geo Pocket Color (73)
game (82 total), one line per game, with what is known about official English releases and fan translation patches:

| `english` | Meaning |
| --- | --- |
| `none` | Japan-only; no English patch is known yet. |
| `partial` | Japan-only; only unfinished English patches (listed in `patches`). |
| `patch` | Japan-only; a complete English fan translation exists (listed in `patches`). |
| `native` | Officially released in English (World, USA, Europe, or bilingual En/Ja cartridge). |

A game is named by its [No-Intro](https://no-intro.org/) name without the bracketed parts. Prototypes, demos, betas,
unlicensed, and aftermarket releases are excluded. If you find a missing or outdated patch, fix the line in
`titles.json` or open an issue.

## Using it

Get the one file you need (Python 3.8 or newer, no packages):

```bash
curl -fsSLO https://raw.githubusercontent.com/PokemonGoDB/neogeo-pocket-claims/main/claim.py
```

| You want to | Run |
| --- | --- |
| See everything in progress | `python3 claim.py list` |
| Find games nobody has started | `python3 claim.py open` (add `--system ngpc`, `--search "pachi"`, `--partial`) |
| Know whether a game is free | `python3 claim.py check "Mezase! Kanji Ou"` |
| Put your name on a game | `python3 claim.py claim "Mezase! Kanji Ou"` |
| Say you are still on it (refreshes the date) | `python3 claim.py claim "Mezase! Kanji Ou"` again |
| Pause it, or leave a note | `python3 claim.py claim "Mezase! Kanji Ou" --status paused --note "back in January"` |
| Record your released patch (and take your name off) | `python3 claim.py release "Mezase! Kanji Ou" --version 1.0 --url https://...` |
| Take your name off without a release | `python3 claim.py done "Mezase! Kanji Ou"` |

The game can be a full title, part of one (`"kanji ou"`), or the ROM's CRC32. For a language other than English add
`--lang Spanish`; two people can hold the same game in different languages. `release --partial` records a patch that
does not translate the whole game yet.

`check` ends with one of these answers:

| Answer | Exit code | Meaning |
| --- | :---: | --- |
| `FREE` or `YOURS` | 0 | Nobody else has claimed this game in this language. |
| `TAKEN` | 1 | Someone else has claimed it. Ask them before starting. |
| `ALREADY IN ENGLISH` or `FREE, BUT ALREADY TRANSLATED` | 2 | Already playable in English. |

## Without the command line

Edit [`claims.json`](claims.json) directly on GitHub and commit (or open a pull request).

## See also

- [Neo Geo Pocket English patches](https://github.com/PokemonGoDB/neogeo-pocket-english-patches)
- [Game Boy claims](https://github.com/PokemonGoDB/gameboy-claims)
- [WonderSwan claims](https://github.com/PokemonGoDB/wonderswan-claims)
