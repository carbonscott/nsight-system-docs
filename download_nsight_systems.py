# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "beautifulsoup4", "markdownify", "lxml"]
# ///
"""
NVIDIA Nsight Systems Documentation Downloader

Downloads all pages from the NVIDIA Nsight Systems documentation,
converts them to Markdown format, and downloads PDFs where available.

Usage: uv run download_nsight_systems.py
"""

import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md

# Configuration
BASE_URL = "https://docs.nvidia.com/nsight-systems/"
OUTPUT_DIR = Path("nsight-systems-docs")
IMAGES_DIR = OUTPUT_DIR / "_images"
PDFS_DIR = OUTPUT_DIR / "_pdfs"
PROGRESS_FILE = Path(".download_progress.json")

SEED_URLS = [
    "https://docs.nvidia.com/nsight-systems/index.html",
    "https://docs.nvidia.com/nsight-systems/ReleaseNotes/index.html",
    "https://docs.nvidia.com/nsight-systems/InstallationGuide/index.html",
    "https://docs.nvidia.com/nsight-systems/UserGuide/index.html",
    "https://docs.nvidia.com/nsight-systems/AnalysisGuide/index.html",
    "https://docs.nvidia.com/nsight-systems/CopyrightAndLicenses/index.html",
    "https://docs.nvidia.com/nsight-systems/Training/index.html",
]

# Pattern to skip archived versions like /2024.5/ or /2023.1.2/
ARCHIVED_PATTERN = re.compile(r"/\d{4}\.\d+(\.\d+)?/")

# Pattern to skip static file URLs (images, css, js, etc.)
STATIC_FILE_PATTERN = re.compile(
    r"\.(png|jpg|jpeg|gif|svg|webp|ico|css|js|woff|woff2|ttf|eot)$", re.IGNORECASE
)

# Pattern to find image references in markdown
IMAGE_PATTERN = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)", re.IGNORECASE)

# Pattern to match heading anchor links like [#](#heading-id "Link to this heading")
HEADING_ANCHOR_PATTERN = re.compile(r'\[#\]\([^)]*"[^"]*"\)')

# Request settings
REQUEST_TIMEOUT = 30
REQUEST_DELAY = 0.5  # Be polite to the server
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; NsightDocsDownloader/1.0)"
}


def log(msg: str) -> None:
    """Print with flush for real-time visibility."""
    print(msg, flush=True)


def load_progress() -> dict:
    """Load progress from file for resumability."""
    if PROGRESS_FILE.exists():
        with open(PROGRESS_FILE) as f:
            return json.load(f)
    return {"completed_urls": [], "downloaded_pdfs": [], "downloaded_images": []}


def save_progress(progress: dict) -> None:
    """Save progress to file."""
    with open(PROGRESS_FILE, "w") as f:
        json.dump(progress, f, indent=2)


def is_valid_url(url: str) -> bool:
    """Check if URL is within nsight-systems docs and not an archived version."""
    if not url.startswith(BASE_URL):
        return False
    if ARCHIVED_PATTERN.search(url):
        return False
    # Skip static files (images, css, js, etc.)
    parsed = urlparse(url)
    if STATIC_FILE_PATTERN.search(parsed.path):
        return False
    # Skip external links and anchors
    if parsed.fragment and not parsed.path:
        return False
    return True


def normalize_url(url: str) -> str:
    """Normalize URL by removing fragments and trailing slashes."""
    parsed = urlparse(url)
    # Remove fragment, keep everything else
    normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    if parsed.query:
        normalized += f"?{parsed.query}"
    return normalized.rstrip("/")


def fetch_page(url: str) -> str | None:
    """Fetch a page and return its HTML content."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        # Ensure proper encoding detection
        response.encoding = response.apparent_encoding or "utf-8"
        return response.text
    except requests.RequestException as e:
        log(f"  Error fetching {url}: {e}")
        return None


def discover_urls(seed_urls: list[str]) -> set[str]:
    """Crawl from seed URLs to discover all documentation pages."""
    log("Discovering URLs...")
    discovered = set()
    to_visit = set(seed_urls)
    visited = set()

    while to_visit:
        url = to_visit.pop()
        if url in visited:
            continue
        visited.add(url)

        normalized = normalize_url(url)
        if not is_valid_url(normalized):
            continue

        log(f"  Scanning: {normalized}")
        html = fetch_page(normalized)
        if not html:
            continue

        discovered.add(normalized)
        soup = BeautifulSoup(html, "lxml")

        # Find all links
        for a in soup.find_all("a", href=True):
            href = a["href"]
            # Resolve relative URLs
            full_url = urljoin(normalized, href)
            full_url = normalize_url(full_url)

            if is_valid_url(full_url) and full_url not in visited:
                to_visit.add(full_url)

        time.sleep(REQUEST_DELAY)

    log(f"  Discovered {len(discovered)} URLs")
    return discovered


def find_pdf_links(soup: BeautifulSoup, base_url: str) -> list[str]:
    """Find PDF download links on a page."""
    pdf_links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.lower().endswith(".pdf"):
            full_url = urljoin(base_url, href)
            pdf_links.append(full_url)
    return pdf_links


def download_pdf(url: str, progress: dict) -> Path | None:
    """Download a PDF file."""
    if url in progress["downloaded_pdfs"]:
        log(f"  Skipping already downloaded PDF: {url}")
        return None

    try:
        response = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, stream=True)
        response.raise_for_status()

        # Extract filename from URL
        filename = urlparse(url).path.split("/")[-1]
        filepath = PDFS_DIR / filename

        with open(filepath, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        progress["downloaded_pdfs"].append(url)
        save_progress(progress)
        log(f"  Downloaded PDF: {filename}")
        return filepath

    except requests.RequestException as e:
        log(f"  Error downloading PDF {url}: {e}")
        return None


def extract_main_content(soup: BeautifulSoup) -> BeautifulSoup | None:
    """Extract the main content area, removing navigation elements."""
    # Try common content containers
    main = (
        soup.find("div", class_="document")
        or soup.find("div", class_="body")
        or soup.find("main")
        or soup.find("article")
        or soup.find("div", {"role": "main"})
    )

    if not main:
        return None

    # Remove navigation elements
    for tag in main.find_all(["nav", "aside"]):
        tag.decompose()

    # Remove header/footer if inside main
    for tag in main.find_all(["header", "footer"]):
        tag.decompose()

    # Remove breadcrumbs
    for tag in main.find_all(class_=re.compile(r"breadcrumb", re.I)):
        tag.decompose()

    # Remove prev/next navigation
    for tag in main.find_all(class_=re.compile(r"(prev|next|navigation)", re.I)):
        tag.decompose()

    return main


def convert_to_markdown(html_content: BeautifulSoup, base_url: str) -> str:
    """Convert HTML content to Markdown."""
    # Convert to markdown
    markdown = md(str(html_content), heading_style="ATX", bullets="-")

    # Post-processing
    # Remove heading anchor links like [#](#heading-id "Link to this heading")
    markdown = HEADING_ANCHOR_PATTERN.sub("", markdown)

    # Fix internal links: .html -> .md
    markdown = re.sub(r"\]\(([^)]+)\.html\)", r"](\1.md)", markdown)

    # Clean up excessive whitespace
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)

    # Remove any remaining navigation artifacts
    lines = markdown.split("\n")
    cleaned_lines = []
    skip_patterns = [
        re.compile(r"^\s*(?:Previous|Next|←|→)\s*$", re.I),
        re.compile(r"^\s*\[(?:Previous|Next)\]", re.I),
    ]

    for line in lines:
        if not any(p.match(line) for p in skip_patterns):
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


def find_images_in_markdown(markdown: str) -> list[tuple[str, str]]:
    """Find all image references in markdown. Returns list of (alt_text, url)."""
    return IMAGE_PATTERN.findall(markdown)


def download_image(url: str, base_url: str, progress: dict) -> str | None:
    """Download an image and return the local path."""
    # Resolve relative URL
    full_url = urljoin(base_url, url)

    if full_url in progress["downloaded_images"]:
        # Return existing local path
        filename = urlparse(full_url).path.split("/")[-1]
        return f"_images/{filename}"

    try:
        response = requests.get(full_url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()

        # Extract filename
        filename = urlparse(full_url).path.split("/")[-1]
        # Handle query strings in filename
        if "?" in filename:
            filename = filename.split("?")[0]

        filepath = IMAGES_DIR / filename

        with open(filepath, "wb") as f:
            f.write(response.content)

        progress["downloaded_images"].append(full_url)
        save_progress(progress)
        log(f"  Downloaded image: {filename}")
        return f"_images/{filename}"

    except requests.RequestException as e:
        log(f"  Error downloading image {full_url}: {e}")
        return None


def update_image_paths(markdown: str, base_url: str, progress: dict) -> str:
    """Download images and update their paths in markdown."""
    images = find_images_in_markdown(markdown)

    for alt_text, img_url in images:
        # Skip data URIs and already-local paths
        if img_url.startswith("data:") or img_url.startswith("_images/"):
            continue

        local_path = download_image(img_url, base_url, progress)
        if local_path:
            # Calculate relative path based on output location
            # For now, use path relative to output root
            markdown = markdown.replace(f"]({img_url})", f"](../{local_path})")

    return markdown


def url_to_filepath(url: str) -> Path:
    """Convert a URL to a local file path."""
    parsed = urlparse(url)
    path = parsed.path

    # Remove base path
    path = path.replace("/nsight-systems/", "")

    # Handle index files
    if path.endswith("/") or not path:
        path = path.rstrip("/") + "/index.html"

    # Convert .html to .md
    if path.endswith(".html"):
        path = path[:-5] + ".md"

    return OUTPUT_DIR / path


def process_page(url: str, progress: dict) -> bool:
    """Process a single page: download, convert, save."""
    if url in progress["completed_urls"]:
        log(f"  Skipping already processed: {url}")
        return True

    log(f"Processing: {url}")

    html = fetch_page(url)
    if not html:
        return False

    soup = BeautifulSoup(html, "lxml")

    # Check for PDF links on this page
    pdf_links = find_pdf_links(soup, url)
    for pdf_url in pdf_links:
        download_pdf(pdf_url, progress)

    # Extract and convert main content
    main_content = extract_main_content(soup)
    if not main_content:
        log(f"  Warning: Could not extract main content from {url}")
        # Still mark as completed to avoid infinite retries
        progress["completed_urls"].append(url)
        save_progress(progress)
        return False

    markdown = convert_to_markdown(main_content, url)

    # Download images and update paths
    markdown = update_image_paths(markdown, url, progress)

    # Save markdown file
    filepath = url_to_filepath(url)
    filepath.parent.mkdir(parents=True, exist_ok=True)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(markdown)

    log(f"  Saved: {filepath}")

    progress["completed_urls"].append(url)
    save_progress(progress)

    time.sleep(REQUEST_DELAY)
    return True


def main():
    """Main entry point."""
    log("=" * 60)
    log("NVIDIA Nsight Systems Documentation Downloader")
    log("=" * 60)

    # Create output directories
    OUTPUT_DIR.mkdir(exist_ok=True)
    IMAGES_DIR.mkdir(exist_ok=True)
    PDFS_DIR.mkdir(exist_ok=True)

    # Load progress
    progress = load_progress()
    log(f"Loaded progress: {len(progress['completed_urls'])} pages already processed")

    # Discover all URLs
    all_urls = discover_urls(SEED_URLS)

    # Filter out already completed
    remaining_urls = [url for url in all_urls if url not in progress["completed_urls"]]
    log(f"URLs to process: {len(remaining_urls)}")

    # Process each page
    success_count = 0
    fail_count = 0

    for i, url in enumerate(sorted(remaining_urls), 1):
        log(f"\n[{i}/{len(remaining_urls)}]")
        if process_page(url, progress):
            success_count += 1
        else:
            fail_count += 1

    # Summary
    log("\n" + "=" * 60)
    log("Download Complete!")
    log(f"  Successful: {success_count}")
    log(f"  Failed: {fail_count}")
    log(f"  PDFs downloaded: {len(progress['downloaded_pdfs'])}")
    log(f"  Images downloaded: {len(progress['downloaded_images'])}")
    log(f"  Output directory: {OUTPUT_DIR.absolute()}")
    log("=" * 60)


if __name__ == "__main__":
    main()
