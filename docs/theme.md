# Theme

The look of the game lives in `app/front-end/src/styles`. Pages and components style themselves from it, so a
new screen should need very little CSS of its own. `index.ts` loads the files below in the right order.

| File | What it holds |
| --- | --- |
| `tokens.css` | Colors, the cut corner, spacing and timing |
| `base.css` | The font, page titles and the page frame |
| `components.css` | Panels, buttons, fields and result chips |
| `bootstrap.css` | Bootstrap's components in this theme |
| `toasts.css` | Pop-up messages |
| `motion.css` | What reduced motion turns off |
| `access.css` | High contrast, keyboard focus and larger text |

## Colors

| Token | Color | Its one job |
| --- | --- | --- |
| `--bg` | `#0d0d17` | The page |
| `--surface`, `--surface-2`, `--surface-3` | `#161625`, `#212437`, `#2c3143` | Panels, then what sits on them |
| `--text`, `--soft`, `--muted` | `#ffebeb`, `#d9ced4`, `#a9a8bd` | Text, from strong to quiet |
| `--red` | `#ff4755` | Actions, and where you are |
| `--jade` | `#27b299` | Winning, and being online |
| `--gold`, `--honor` | `#c9a86a`, `#f0dba6` | Ranks and honors only |

For small text on a dark panel use `--red-text` and `--jade-text`, which are lighter.

## Building blocks

- `panel` is the cut-corner box. Add `gilded` for something the player earned, and `crowned` for the one panel a
  screen is about.
- `button` is red. Add `quiet` for a second choice, `small` in tight places, and `hero` for the main button of a
  screen.
- `honor` colors a rank, level or score.
- `<Crest>` frames a portrait, `<Meter>` is a gold bar that fills up, and `<Wordmark>` writes the name of the game.
- `<RankEmblem>` draws the emblem of a rank, with more feathers for a higher tier. The picture is hidden from screen
  readers, so always write the name.
- `<Slab>` shows a character on a leaning color, with the color from `lib/game/characters.ts`. A new character needs a
  cutout there too: a picture with nothing behind it.
- `components/stats` holds what the statistics are drawn with: `<Figures>` for numbers with their names, `<Columns>`
  for bars, and `<Zones>` for the parts of a paddle.
- Bootstrap classes such as `btn btn-primary`, `form-control` and `nav-tabs` already match.

The font is Tektur, for every size of text. Its narrow width, `font-stretch: 75%`, is for large titles. It covers
Latin letters only, so Arabic ones come from Changa.

## What the browser would draw by itself

- Write `title` and `required` as usual. `<Hints>` in the root layout shows the title and the message of a wrong field
  in our style.
- Lists (`select` with `text-input`), sliders (`range`) and color fields are styled. Browsers that don't let a page
  draw an open list show their own, in dark. The color chooser always belongs to the browser.
- `empty` is for a list with nothing in it, or that could not be loaded. It draws the small table by itself.
- A page that crashes shows `<ErrorScreen>` and keeps the menus around it. A page whose data can't be loaded shows
  `<ErrorScreen code={errorFor(status)} />`, with the `status` of `usePageData`.
- Every error in `src/lib/errors.ts` also has its own address, such as `/error/503`, for redirects from the back end.
  Its words are under `error` in `src/text/en.json`.

## Menus and sizes

`components/Frame/pages.ts` lists the five pages of the menu. They have the whole menu at the side from 1280 pixels, only
its icons from 768, and a bar at the bottom under that. Addresses from before these pages are sent on in
`next.config.mjs`.

## Around a match

`components/MatchScreens` holds the screens before and after a match, for every kind of match:

- `<MatchStage>` shows the right one for a match on the server: match found, character select, versus, the table and
  the result. Pages only add the buttons of the result.
- `<CharacterSelect>`, `<VersusIntro>` and `<MatchResult>` also work alone, as in the matches at one keyboard.
- `<RewardPanel>` shows what a ranked match changed: experience, level and place.

The trail, sparks, screen shake and slow motion are in `components/PongGame`: `trail.ts`, `sparks.ts` and `effects.ts`.

## Sounds

`src/lib/sound.ts` makes every sound effect in the browser, without audio files. Play one with
`playSound('hit')`. The mute button and the volume are already taken into account.

Buttons, links, switches and pop-up messages get their sound without any code. To change one, put
`data-sound="confirm"` on it or around it. `data-sound="none"` keeps it quiet. Pointing at a control ticks softly, and
`data-hover-sound` makes that louder for something large.

In a match, `PongGame/effects.ts` plays the ball and the points, and `lib/game/messages.ts` plays what is around
them: `found`, `count`, `victory` and `defeat`.

The music was made for the game, so it needs no licence or credit. `scripts/music/tracks.mjs` holds the notes of its two
tracks and `band.mjs` the instruments. After a change, `npm run make-music` writes the files in `public/assets/music`.
`src/lib/music.ts` chooses what plays: a table on the screen calls `useMatchMusic()`, and everywhere else the menu track
plays. Players turn it off or change its volume under Settings, Language and sound. It goes quieter under the sound guide.

## Motion

Players choose reduced motion under Settings, Sound and motion. Until they do, their device decides. CSS
animations follow that choice without extra work. Effects made in JavaScript have to ask `motionIsReduced()` from
`src/lib/preferences.ts`.

## Low vision and screen readers

Players choose these under Settings, Accessibility. The contrast follows their device until they do.

- **High contrast** gives the color tokens other values, so a screen that uses tokens needs no extra work. A 3D scene
  or a chart can't read them: ask `contrastIsHigh()` from `src/lib/preferences.ts`, or take the colors from
  `lookOf()` and `chartColors`.
- **Text size** grows everything in `rem`. Use `rem` for text and for the width of what holds it, and let rows wrap.
  Check a new screen at 150% on a phone.
- **What only shows on the screen**, such as a point, is read aloud with `announce()` from `src/lib/announce.ts`.
  Text that appears on the page needs only `role="status"`.
- **Icon buttons** need a name in `aria-label`. Pictures that say something need `alt`, and decoration gets `alt=""`.
- **Every page** has a title from `src/lib/pageTitle.ts`. Going to another page moves the focus to its content.
- **The sound guide** in `src/lib/game/ballGuide.ts` plays where the ball will reach the player's side: the ear says
  which way to move, the pitch how far, and a high tone in both ears that the paddle is in place.

## Words and languages

The game speaks English, French and Arabic. The words are in `src/text`, one file for each language, and `en.json` is
the one to start from. A player's choice is kept in the `language` cookie. Without it, the browser's languages decide.

- Read words with `t('sound.on')` from `src/lib/text.ts`, only while something renders or answers an event. At the top
  of a file it's too early to know the language. Server components use `const t = await getText()` from
  `src/lib/serverText.ts`.
- Put values in braces, `"Level {level}"`, and pass them along: `t('profile.level', { level })`. Words that depend on a
  number have one text for each plural form, such as `{ "one": "{count} hit", "other": "{count} hits" }`. Arabic has up to
  six. `<Phrase>` puts elements, such as keys, inside a sentence.
- Write numbers, dates and units with `src/lib/stats.ts`, and months and countries with `src/lib/names.ts`.
- `npm run check-text` finds keys and values that a language lacks. The TypeScript check knows the keys of `en.json`.
- A new language is one more file in `src/text`, a line in `src/lib/languages.ts` and in `src/lib/serverText.ts`, and
  one in `LANGUAGES` of the back end's settings.

Messages of the back end go through `gettext("…")` and are translated in `app/back-end/locale`. After a change, run
`python manage.py makemessages -a --no-location --no-wrap` and `python manage.py compilemessages`, and commit the `.mo`
files too, because the servers have no compiler for them. Messages over WebSockets, and notifications, stay in English
there, and `src/lib/serverWords.ts` translates them.

### From right to left

Arabic mirrors the page, so write styles with `margin-inline-start`, `inset-inline-end` and `text-align: start` instead
of left and right. For what these can't turn around, `tokens.css` has `var(--to-end)` as the angle of a gradient and
`var(--flip)` as a factor for `translateX`. Arabic letters are taller: write tight lines as
`line-height: calc(0.8 * var(--tall))`.

Everything on a table keeps its sides in every language, because the paddles do. Those parts have `dir="ltr"`, and
their styles use left and right.
