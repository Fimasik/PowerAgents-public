---
description: Convert Markdown to PDF with proper Cyrillic support and formatting
allowed-tools: Bash
argument-hint: <source.md> [output.pdf]
---

# Markdown to PDF Converter

Convert markdown files to PDF with proper styling, Cyrillic support, and preserved formatting.

## Input

- `$ARGUMENTS[0]` — Source markdown file path (required)
- `$ARGUMENTS[1]` — Output PDF path (optional, defaults to same name with .pdf extension)

## Style Configuration

| Setting | Value | Purpose |
|---------|-------|---------|
| Font | PT Sans | Cyrillic support with bold/italic |
| Mono Font | PT Mono | Code blocks |
| Margins | 1.5cm | Compact, uses full page |
| Page Style | empty | No page numbers |
| Font Size | 12pt | Readable, standard |
| PDF Engine | xelatex | Unicode support |

## Execution

```bash
# Parse arguments
SOURCE="$ARGUMENTS[0]"
if [ -z "$SOURCE" ]; then
    echo "Error: Source file required"
    echo "Usage: /md-to-pdf <source.md> [output.pdf]"
    exit 1
fi

OUTPUT="$ARGUMENTS[1]"
if [ -z "$OUTPUT" ]; then
    OUTPUT="${SOURCE%.md}.pdf"
fi
```

Run the conversion:

```bash
[ -x /usr/libexec/path_helper ] && eval "$(/usr/libexec/path_helper)"; \
sed 's/^---$//' "$SOURCE" | \
pandoc -o "$OUTPUT" \
    --pdf-engine=xelatex \
    -V mainfont="PT Sans" \
    -V monofont="PT Mono" \
    -V geometry:"margin=1.5cm" \
    -V pagestyle=empty \
    -V fontsize=12pt \
    -V linkcolor=black \
    -V urlcolor=black
```

## Output

Report result:
- File path and size
- Any warnings (e.g., missing emoji characters)

## Platform

Written for macOS: `/usr/libexec/path_helper`, Homebrew and the preinstalled PT Sans font. Elsewhere, install pandoc, a XeLaTeX distribution and the PT Sans and PT Mono fonts with the system package manager.

## Dependencies

Required tools (install if missing):
- `pandoc` — `brew install pandoc`
- `basictex` — `brew install --cask basictex` (requires sudo)
- PT Sans font — pre-installed on macOS

## Notes

- Horizontal rules (`---`) are removed from source
- Emoji may not render (font limitation)
- Bold, italic, lists, and headings are preserved
- Links are styled in black (no blue underlines)
