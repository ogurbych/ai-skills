# Story and editing

Goal: a potential client watches one real person describe the problem they have themselves, sees proof, and trusts the team that solved it.

## Plot

A typical order. Change it when the transcripts suggest a better one.

1. **Problem.** What was at stake for the client
2. **Earlier attempts.** What they tried and why it was not enough
3. **Choice.** Why this team
4. **Work.** How it went, including a difficulty that was solved
5. **Result.** The outcomes the user asked to demonstrate
6. **Advice.** What the client would tell a peer

Present the plot as a table before writing `edit_plan.json`: time, speaker, source time code, the words, the visual, the reason it is there. If a row has no reason, delete it.

## Rhythm

- Client speaks → visual of those words → engineer extends the same point → visual → next point.
- The client opens and closes the story and has the largest share of speaking time.
- Most segments last 8-25 seconds. Cut on finished sentences and leave about 0.15 s around the words.
- Do not repeat a thought. If both people say it, keep the more specific one.
- Total length 4-8 minutes, everything included.

## edit_plan.json

`start`, `end` and `remove` are seconds in the **source** file. `from` and `to` are seconds inside the **finished segment**, after removals.

| Field | Meaning |
| --- | --- |
| `id` | Unique name. Use it when discussing fixes |
| `source` | Key from `sources` in `project.json` |
| `start`, `end` | Part of the source to use |
| `remove` | Ranges to cut out, e.g. `[[44.12, 44.80]]` for an "um" |
| `beat`, `chapter` | Working label; YouTube chapter that starts here |
| `visual` | `file` (image or video), `from`, `to`, `speaker`: `corner` or `none`, `corner`: `bottom_right`, `bottom_left`, `top_right`, `top_left` |
| `quote` | `text`, `author`, `from`, `to` |
| `lower_third` | Name caption. By default shown when a speaker first appears |

YouTube needs at least 3 chapters of 10 seconds or more.

In `project.json`, `main_crop` and `face_crop` are `[width, height, x, y]` in source pixels. Use them for two-person call recordings: `main_crop` picks the frame, `face_crop` picks the face for the corner window. To find the values, extract a frame and look at it.

`--check` rejects a plan that reuses the same footage, puts a quote over a visual or runs outside a source.

## Visuals

- Show what is being said at the moment it is said. A visual that only decorates is removed.
- Good: product screens, before/after, a simplified flow, one number, annotated examples.
- One idea per visual, readable on a phone, inside a 5% margin. Leave the speaker's corner empty.
- Use the company's design system for infographics and quotes. The client's colors are for the client's splash screen and product.
- With `"speaker": "none"`, keep it under about 10 seconds.
- 1920×1080 or larger. For a 4K master, make still images at 3840×2160.

## Quotes on screen

3-5 in the whole video, each a sentence a buyer would forward to a colleague. Verbatim, up to about 15 words, on screen while it is spoken or right after, 4-6 seconds.
