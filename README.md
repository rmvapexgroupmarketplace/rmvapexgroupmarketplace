# RMV APEX GROUP™ — Official Knowledge & Digital Innovation Hub

**Discover • Explore • Learn • Grow • Innovation • Enterprise • Excellence**

This repository contains the RMV APEX GROUP™ website and its browser-based digital tools.

## Repository structure

```text
.
├── index.html             # Main website homepage
├── build.py               # Discovers tools and creates the deployable site
├── README.md              # Project and publishing instructions
├── tools/
│   └── your-tool-slug/
│       ├── tool.json      # Tool name, description, category, icon and entry page
│       └── index.html     # The tool's browser-based page
└── dist/                  # Generated output; created by build.py
```

The `tools/` directory may be empty until tools are ready. The builder does not create sample tools or placeholder tool folders.

## Add a new tool

1. Create a folder inside `tools/` using a short, lowercase, hyphen-separated name, for example `tools/example-calculator/`.
2. Add the tool's working page, normally `index.html`.
3. Add a `tool.json` file in the same folder. Example:

```json
{
  "name": "Example Calculator",
  "description": "A short explanation of what this tool calculates.",
  "category": "Calculators",
  "icon": "🧮",
  "entry": "index.html"
}
```

4. Make sure the `entry` file exists and is inside that tool's folder. Tools without valid metadata or an existing entry page are skipped.
5. Commit and push the new tool folder to GitHub.

## Build the website

The build script uses only the Python standard library. Python 3.10 or later is recommended.

Run from the repository root:

```bash
python build.py
```

The script reads `index.html`, discovers valid tools in `tools/`, and writes the generated website to `dist/`:

- `dist/index.html` — homepage with the automatically generated tool directory.
- `dist/tools/` — copies of the tool folders, when the source `tools/` directory exists.

If no valid tools are found, the homepage keeps its “Free tools are being prepared” message. The script stops with an error if the expected homepage placeholder is missing, rather than silently changing an unexpected page layout.

## Publishing / deployment

For static hosting, configure the hosting provider to:

- use the repository root as the source;
- run `python build.py` as the build command; and
- publish the `dist` directory as the output directory.

If your hosting provider does not run build commands, run the build locally and publish the generated contents of `dist/` using that provider's normal deployment process. Keep `dist/` as generated output; edit the source `index.html` and `tools/` folders instead.

## Important notes

- A tool appears in the public directory only when its folder contains a valid `tool.json` and the declared entry page exists.
- The tool directory is generated during the build; do not manually add tool cards to the generated output.
- Review and test each tool before publishing it.
- Do not put passwords, API keys, private tokens, or other secrets in public HTML, JavaScript, JSON, or this repository.

---

© 2026 RMV APEX GROUP™. All rights reserved.
