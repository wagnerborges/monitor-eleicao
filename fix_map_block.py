"""
Fix the broken map JS block in build_dashboard.py.

Replaces the old map JS block (between the two markers) with:
  1. Close the current html_parts.append(triple-quote) string
  2. html_parts.append('const PIMAP_GEO=')
  3. html_parts.append(PIMAP_GEOJSON)  <- Python var from build-time IBGE fetch
  4. html_parts.append(';\n')
  5. html_parts.append(NEW_MAP_JS)     <- from new_map_js.py
  6. Re-open html_parts.append(triple-quote) for the rest of the JS

Also adds 'from new_map_js import NEW_MAP_JS' at top of build_dashboard.py.
"""

MAP_MARKER    = '\n// \u2500\u2500\u2500 MAPA ELEITORAL \u2500\u2500\u2500\n'
INSIGHT_MARKER = '\n// \u2500\u2500\u2500 INSIGHTS POR CANDIDATO \u2500\u2500\u2500\n'

with open('build_dashboard.py', encoding='utf-8') as f:
    src = f.read()

i1 = src.find(MAP_MARKER)
i2 = src.find(INSIGHT_MARKER)

if i1 < 0 or i2 < 0:
    print('ERROR: markers not found')
    exit(1)

print(f'Replacing chars {i1}..{i2}  ({i2-i1} chars)')

# The replacement text that goes between the two markers in the Python source.
# This closes the open triple-quoted string, does the injection, and re-opens.
REPLACEMENT = (
    '\n'
    '""")  # close JS string before GeoJSON injection\n'
    "html_parts.append('const PIMAP_GEO=')\n"
    "html_parts.append(PIMAP_GEOJSON)\n"
    "html_parts.append(';\\n')\n"
    "html_parts.append(NEW_MAP_JS)\n"
    'html_parts.append("""'
    # no newline here — INSIGHT_MARKER starts with \n so it joins cleanly
)

new_src = src[:i1] + REPLACEMENT + INSIGHT_MARKER + src[i2 + len(INSIGHT_MARKER):]

# Add import at top if not already present
IMPORT_LINE = 'from new_map_js import NEW_MAP_JS\n'
if IMPORT_LINE not in new_src:
    # insert after the first import line block (after "import json, os, ...")
    first_import_end = new_src.find('\n', 0) + 1
    new_src = new_src[:first_import_end] + IMPORT_LINE + new_src[first_import_end:]

with open('build_dashboard.py', 'w', encoding='utf-8') as f:
    f.write(new_src)

print('build_dashboard.py patched successfully.')
print('Total lines:', new_src.count('\n'))
