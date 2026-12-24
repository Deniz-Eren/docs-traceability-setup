# Optional Doxygen Integration

The target project can enable an optional Doxygen source documentation flow. The
integration is off by default. It adds source HTML pages, a source link map, and
stable Sphinx links to need items.

## Configuration

Set these keys in `.docs-traceability-setup.yml` under `build`:

```yaml
build:
  doxygen: off                      # "off", "on", or "auto"
  doxygen_output_dir: doxygen       # Path under <build>/docs
  doxygen_relative_link_base: ""    # Default: ../<output_dir>/html
  doxygen_external_base_url: ""     # Optional public Doxygen HTML base URL
  external_base_url: ""             # Optional public Sphinx manual base URL
```

- **`build.doxygen`:** `off` skips Doxygen. `on` requires Doxygen and stops
  configuration when it is missing. `auto` enables the integration only when
  `doxygen` is on `PATH`. The default is `off`.
- **`build.doxygen_output_dir`:** Sets the Doxygen output directory. A relative
  path is resolved below `<build>/docs`. An absolute path is also permitted.
- **`build.doxygen_relative_link_base`:** Sets the relative URL base from the
  Sphinx HTML root to the Doxygen HTML directory. When empty, the extension
  derives `../<doxygen_output_dir>/html`.
- **`build.doxygen_external_base_url`:** Sets the public URL of the Doxygen HTML
  output. It overrides the relative base for exported manuals.
- **`build.external_base_url`:** Sets the public URL of the exported Sphinx
  manual. Source links combine it with the relative link base, and
  `needs-links.json` page URLs use it directly.

When you render the templates, replace `{{DOXYGEN_MODE}}`,
`{{DOXYGEN_OUTPUT_DIR}}`, `{{DOXYGEN_RELATIVE_LINK_BASE}}`,
`{{DOXYGEN_EXTERNAL_BASE_URL}}`, and `{{EXTERNAL_BASE_URL}}` with the
configuration values.

## Provided Files

- **`config/doxygen/Doxyfile.in`:** Doxygen template configured by CMake into
  `<build>/docs/<doxygen_output_dir>/Doxyfile`. It enables HTML, source
  browsing, the tagfile, and Graphviz when `dot` is available.
- **`tools/traceability/doxygen_tagfile_to_links.py`:** Standard-library
  converter from the Doxygen XML tagfile to a stable JSON link map. Use
  `--tagfile <path> --output <path>` to run it directly.
- **`config/sphinx/source_links.py`:** Sphinx extension that rewrites source
  links from `need-code-trace` to Doxygen source pages and line anchors.
- **`config/sphinx/needs_links.py`:** Sphinx extension that exports
  `needs-links.json` after a successful HTML or needs build.
- **`tests/traceability/test_doxygen_tagfile.py`:** Unit tests for tagfile
  parsing, path normalization, member anchors, and sorted JSON output.
- **`tests/traceability/test_source_links.py`:** Unit tests for relative and
  external source-link rewriting, doctree replacement, and needs-link export.
- **`containers/Containerfile`:** Container template with CMake, Python,
  Doxygen, and Graphviz installed.

## CMake Targets and CTest Fixture

When Doxygen is enabled, `docs/CMakeLists.txt` defines these targets:

- `docs-doxygen` runs Doxygen with the configured Doxyfile.
- `docs-doxygen-links` converts the tagfile to `<build>/docs/doxygen-links.json`
  and depends on `docs-doxygen`.
- `docs` and `docs-needs` depend on `docs-doxygen-links` so the link map exists
  before Sphinx builds.

CTest uses fixtures so that the build gates share one Doxygen run:

- `docs.doxygen` sets fixture `docs_doxygen`.
- `docs.doxygen.links` requires `docs_doxygen` and sets fixture
  `docs_doxygen_links`.
- `docs.html`, `docs.needs`, and `docs.audit` require `docs_doxygen_links`.

When `build.doxygen` is `off`, CMake does not define the Doxygen targets or
fixture tests, and the existing build gates do not change.

## Tagfile Link Map

The converter parses `<compound kind="file">` entries and writes deterministic
JSON with sorted keys:

```json
{
  "schema_version": 1,
  "files": {
    "src/power/monitor.c": {
      "page": "monitor_8c.html",
      "source": "monitor_8c_source.html",
      "members": {
        "monitor_sample": "monitor_8c.html#a123456789"
      }
    }
  }
}
```

The map includes both the source file name and the `path/name` form when Doxygen
supplies them. The `source` page name is derived from the reference page name
with the `_source.html` suffix.

## Sphinx Source Links

The `need-code-trace` directive attaches `source_file` and `source_line`
attributes to source references. On `doctree-resolved`, `source_links.py` looks
up each file in the link map and rewrites the link:

- With a line number, it uses the Doxygen source page and anchor `#lNNNNN`.
- Without a line number, it uses the Doxygen reference page.
- With `build.external_base_url`, it builds an absolute URL from the exported
  manual base and relative link base.
- With `build.doxygen_external_base_url`, it builds an absolute URL from the
  Doxygen base directly.
- Without a link map, the existing repository source links stay unchanged.

## Stable Needs Links Export

On `build-finished`, `needs_links.py` writes
`<build>/docs/needs/needs-links.json`. The file is a stable, sorted mapping from
each need ID to its page URL and anchor:

```json
{
  "SWR_POWER_MONITOR": {
    "page_url": "20-system/power.html",
    "anchor": "SWR_POWER_MONITOR"
  }
}
```

When `build.external_base_url` is set, `page_url` is absolute. Downstream tools
such as the AIR app can read this file without parsing Sphinx HTML.

## Container Template

The target `containers/Containerfile` installs CMake, Python, Doxygen, Git,
Graphviz, and Make. Build it with Docker or Podman when the host lacks the
documentation tools. It is a template only; the project build does not require a
container.

## Verification

Run the target tests and build gates:

```bash
python -m unittest discover -s tests/traceability
cmake -B build -DDOCS_DOXYGEN_MODE=on
cmake --build build
ctest --test-dir build -L docs --output-on-failure
```
