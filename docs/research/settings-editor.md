# Structured settings editor

Design for a widget that edits the UPAI Settings and UPAI Tool Option text
fields as structured data. No widget is built in this round.

## Problem

Four settings are free text today:

- `resolutions` is a comma list of labels.
- `aspect_ratios` is a comma list of `width:height` labels.
- `size_overrides` is one `resolution aspect = WxH` line per cell.
- `choices` on a UPAI Tool Option is a comma list of tokens.

A typo does not block typing. Before 0.2.0 the export dropped bad lines, bad
labels and misaligned sizes without telling the author. The 0.2.0 export now
turns every skip into a warning, but the warning names a line number or a bare
label. The author still has to find the cell by hand.

The strings also drive runtime math. `sizing.parse_size_overrides` builds the
override table. `sizing.resolve_size` fills the remaining resolution x aspect
cells from `SHORT_SIDE` and rounds to `align`. The editor must keep those inputs
and outputs unchanged.

## Goal

Edit the same four values with chips and a grid. Write back exactly the strings
the nodes store today. No protocol or wire change, no node input change, no
stored format change.

## Editor layout

### Chips

One chip row per list.

- `resolutions` chips hold a resolution label.
- `aspect_ratios` chips hold a ratio label.
- Tool option `choices` chips hold a choice token.

Add with Enter or a trailing `+` chip. Remove with Backspace on the focused chip
or its `x` button. A chip shows the export warning inline when the label is
invalid.

### Grid

A table with one row per resolution and one column per aspect ratio. Each cell
shows either:

- the override size in `WxH` form, or
- a grey placeholder with the computed size from `resolve_size` when the cell
  has no override.

The placeholder is computed with the current `align` and the resolution short
side, exactly as `build_sizes` does today. It is never written. Only an explicit
override becomes a line in `size_overrides`.

Each cell has a reset control. Reset removes the override and returns the cell
to its computed placeholder. Reset all removes every override and writes an
empty `size_overrides`.

### Align

Before save, each explicit size is checked against `align`. A size that is not a
multiple of `align` blocks save until it is corrected or the override is reset.
The check matches the export warning exactly. It never rewrites a size on its
own.

### Write back

The editor rebuilds the four stored strings from state and writes them to the
node inputs. The serialized form is byte for byte the current form:

- `resolutions`: labels joined with `,` in chip order.
- `aspect_ratios`: labels joined with `,` in chip order.
- `choices`: tokens joined with `,` in chip order.
- `size_overrides`: one `resolution aspect = WxH` per non-reset cell, newline
  separated, resolution then aspect order.

No marker, version or extra key is added. A graph saved by the editor loads in
every 0.2.0 runtime unchanged.

## Widget state model

```text
SettingsEditorState
  mode: read-only | edit
  resolutions: Chip[]
  aspects: Chip[]
  align: number
  overrides: Map<"resolution\u0000aspect", {width, height}>
  warnings: Map<warningId, {row?, column?, chipIndex?, line?}>
  dirty: boolean
```

`Chip` is `{ value: string, error?: string }`. The stored strings are derived,
never kept as separate state, so a chip edit cannot desync from the node input.

Tool option choices use a second `Chip[]` state keyed by the option name. The
option name, kind and default values stay in their existing inputs.

## Warning to cell mapping

The 0.2.0 warnings are turned into a location before render.

| Warning | Target |
| --- | --- |
| `size_overrides line N: <text> is malformed` | override list, line N |
| `size_overrides line N: R x A is not a known resolution and aspect` | cell (R, A) plus row R and column A chips |
| `size_overrides line N: R x A is not a known resolution` | cell (R, A) plus row R chip |
| `size_overrides line N: R x A is not a known aspect` | cell (R, A) plus column A chip |
| `size_overrides line N: R x A = WxH is not a multiple of align` | cell (R, A) |
| `size_overrides line N: R x A repeats an earlier size` | cell (R, A) at line N |
| `resolutions has an empty entry` | resolutions chip row |
| `aspect_ratios has an empty entry` | aspect chip row |
| `aspect_ratios entry L is not a width:height ratio` | chip L |
| `resolution L is not a video label` | chip L |
| `resolution L is not an image label` | chip L |
| `tool option NAME choices is empty` | choices chip row for NAME |
| `tool option NAME choices has an empty entry` | choices chip row for NAME |
| `tool option NAME choices entry C must match [a-z0-9_]{1,16}` | chip C |
| `tool option NAME choices has more than 8 entries` | choices chip row for NAME |

A warning with no cell target stays in the export toast and the override list.
The editor never hides a warning it cannot place.

## Keyboard

- Tab and Shift+Tab move between chip rows and the grid.
- Enter on a chip row adds the typed label. Enter on a cell starts editing.
- Escape cancels chip or cell editing.
- Backspace on an empty chip input removes the previous chip with focus.
- Arrow keys move the focused cell. Enter commits the value. Delete resets it.
- Warning changes are announced through `aria-live="polite"`.

## Small screen

- Chips wrap to as many rows as needed.
- The grid scrolls horizontally with a frozen first column of resolution
  labels.
- Below the grid width, each resolution becomes a stacked group and each aspect
  a row inside it, so no cell is smaller than a tap target.
- Reset all stays reachable above the stacked groups.

## Phased path

### 0.2.1: read-only grid

Parse the existing strings with the same functions the runtime uses. Show chips
and the resolution x aspect grid with computed placeholders. Render every export
warning against its chip or cell. No input changes. This is the smallest step
that makes bad cells visible.

### 0.2.1 or later: editable chips

Make the three chip rows editable and write back the same comma lists. The grid
stays read-only. Add the align check on save for the tool option and label
rules.

### Later: grid editing

Make cells editable, add per-cell reset and reset all, and add the align check
before save. Write back the same `size_overrides` lines. This is the only phase
that touches override text, and it still produces the current format.

## Limits

- No widget is built in this round.
- No protocol or stored format change. The node inputs and the export warning
  set stay exactly as they are in 0.2.0.
- The editor is a view over existing strings. Export and runtime remain the only
  parsers and keep the final say.
