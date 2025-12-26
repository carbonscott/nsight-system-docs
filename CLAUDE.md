# NVIDIA Nsight Systems Documentation Download & Conversion Handoff Document

## Project Overview

Objective: Download all pages from the NVIDIA Nsight Systems documentation and convert them to Markdown format, with PDFs where available.

Documentation URL: https://docs.nvidia.com/nsight-systems/

Version: 2025.6

Total Pages: Approximately 100+

---

## Seed URLs for Dynamic Crawling

These are starting points for the crawler - it will discover all linked pages automatically.

### Main Documentation Sections

| # | Page | URL |
|---|------|-----|
| 1 | Main Index | https://docs.nvidia.com/nsight-systems/index.html |
| 2 | Release Notes | https://docs.nvidia.com/nsight-systems/ReleaseNotes/index.html |
| 3 | Installation Guide | https://docs.nvidia.com/nsight-systems/InstallationGuide/index.html |
| 4 | User Guide | https://docs.nvidia.com/nsight-systems/UserGuide/index.html |
| 5 | Post-Collection Analysis Guide | https://docs.nvidia.com/nsight-systems/AnalysisGuide/index.html |
| 6 | Copyright and Licenses | https://docs.nvidia.com/nsight-systems/CopyrightAndLicenses/index.html |
| 7 | Training | https://docs.nvidia.com/nsight-systems/Training/index.html |

---

## Expected Output Directory Structure

```
nsight-systems-docs/
├── _images/           # Downloaded images (PNG, JPG, SVG, GIF, etc.)
├── _pdfs/             # Downloaded PDFs (preferred format when available)
├── index.md
├── ReleaseNotes/
│   └── index.md
├── InstallationGuide/
│   └── index.md
├── UserGuide/
│   └── index.md       # Large file - CLI has 100+ options documented inline
├── AnalysisGuide/
│   └── index.md
├── Training/
│   └── index.md
└── CopyrightAndLicenses/
    └── index.md
```

---

## Key Content Areas

### User Guide (Extensive - 60+ topics)
- CLI Command Options (100+ switches with parameters)
- CUDA Trace, cuDNN, OpenMP, NVTX, OpenGL, Vulkan, Direct3D
- GPU Profiling (metrics, context switch, NVML)
- Python Profiling (backtrace, GIL, PyTorch, Dask)
- Network Profiling (MPI, NCCL, InfiniBand, UCX, EFA)
- Container/Kubernetes support
- Multi-platform (Linux, Windows, QNX, Tegra)

### Analysis Guide (40+ topics)
- Timeline View navigation
- Events View and Function Tables
- Multi-Report analysis
- Flame Graph generation
- Symbol resolution

---

## Recommended Approach: Python Script with uv

Use a single self-contained Python script with PEP 723 metadata:

```python
# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "beautifulsoup4", "markdownify"]
# ///
```

Run with: `uv run download_nsight_systems.py`

### Script Features Required:
1. **Dynamic URL discovery** - crawl from seed URLs
2. **Skip archived versions** - filter `/YYYY.X/` patterns
3. **Prefer PDFs** - download PDFs when available
4. **Extract main content** - remove nav/header/footer
5. **Download images** - save to `_images/`
6. **Progress tracking** - resume interrupted downloads
7. **Flushed output** - real-time progress visibility

---

## Lessons Learned

### 1. Images Are NOT Automatically Handled

HTML-to-Markdown converters only convert `<img>` tags to markdown syntax - they do NOT download image files.

**Solution:** Scan markdown for image references and download them:
```python
import re
IMAGE_PATTERN = re.compile(r'!\[.*?\]\(([^)]+\.(?:png|jpg|jpeg|gif|svg|webp))\)', re.IGNORECASE)
```

### 2. Extract Main Content Only

Converting full HTML produces noisy output with navigation, headers, footers.

**Solution:** Use BeautifulSoup to extract main content:
```python
main = soup.find("div", class_="document") or soup.find("main") or soup.find("article")
for nav in main.find_all(["nav", "aside"]):
    nav.decompose()
```

### 3. Post-Processing Required

After conversion, clean up:
- Fix internal links: `.html` -> `.md`
- Remove prev/next navigation links
- Clean up excessive whitespace

### 4. Progress Tracking for Resumability

Save completed URLs to JSON for resume capability:
```python
progress = {"completed_urls": [], "downloaded_pdfs": []}
```

### 5. Use uv with Inline Script Metadata (PEP 723)

Self-contained script with dependencies declared inline. Run with `uv run script.py`.

### 6. Dynamic URL Discovery

**Critical:** Static URL lists miss pages. Crawl dynamically:
- Start with seed URLs (index pages)
- Parse each page for internal links
- Filter to stay within `/nsight-systems/` path
- Build complete URL set before downloading

### 7. Skip Archived Versions

NVIDIA docs include many archived versions that bloat downloads:
```python
ARCHIVED_PATTERN = re.compile(r"/\d{4}\.\d+(\.\d+)?/")
if ARCHIVED_PATTERN.search(url):
    continue  # Skip archived version
```
- Keep: `/nsight-systems/UserGuide/`
- Skip: `/nsight-systems/2024.5/UserGuide/`

### 8. Prefer PDFs When Available

NVIDIA provides official PDFs for many sections - use them:
- Check each index page for PDF download links
- Download PDFs to `_pdfs/` directory
- Skip HTML-to-Markdown for sections with PDFs
- Better formatting, no conversion artifacts

### 9. Flush Output for Visibility

Python buffers stdout, hiding progress in long-running scripts:
```python
def log(msg: str) -> None:
    print(msg, flush=True)
```

---

## Checklist

- [ ] Install required tools (uv with PEP 723 script)
- [ ] **Use dynamic URL crawling** (not static list)
- [ ] **Filter out archived versions** (skip /YYYY.X/ paths)
- [ ] **Download PDFs where available** (preferred over scraping)
- [ ] Extract main content (not full HTML with nav/header/footer)
- [ ] Convert remaining HTML to Markdown
- [ ] Download referenced images to `_images/`
- [ ] Post-process: fix .html -> .md internal links
- [ ] Post-process: remove navigation artifacts
- [ ] Verify code blocks render correctly (Bash, Python)
- [ ] Verify tables render correctly (CLI options especially)
- [ ] Check for proper heading hierarchy
- [ ] Organize files into proper directory structure
- [ ] Test Markdown files render properly

---

Document prepared: December 25, 2025
Documentation version: 2025.6
Base URL: https://docs.nvidia.com/nsight-systems/
