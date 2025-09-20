import importlib.resources as imres
import re
from html.parser import HTMLParser

import attr
from ebooklib import epub

from .model import Image


@attr.s
class BookDetails:
    identifier = attr.ib()
    series = attr.ib()
    title = attr.ib()
    filename = attr.ib()
    subfolder = attr.ib()
    author = attr.ib()
    collection = attr.ib()
    description = attr.ib()
    tags = attr.ib()
    cover_image = attr.ib()
    toc = attr.ib()
    contents = attr.ib()
    images = attr.ib()
    complete = attr.ib()


@attr.s
class CollectionMetadata:
    collection_id = attr.ib()
    collection_title = attr.ib()
    position = attr.ib()


DEFAULT_STYLE_CSS_PATH = "res/style.css"
CACHED_STYLE_CSS = None


def read_default_style_css():
    return imres.files(__package__).joinpath(DEFAULT_STYLE_CSS_PATH).read_text()


def get_css(style_css_path):
    global CACHED_STYLE_CSS

    if CACHED_STYLE_CSS:
        return CACHED_STYLE_CSS

    # always the same during the execution, so read once and cache
    if style_css_path:
        with open(style_css_path, encoding="utf-8", errors="ignore") as f:
            CACHED_STYLE_CSS = f.read()
    else:
        CACHED_STYLE_CSS = read_default_style_css()

    return CACHED_STYLE_CSS


class ContentHTMLParser(HTMLParser):
    """Parser to extract and clean content from J-Novel Club HTML."""
    
    def __init__(self):
        super().__init__()
        self.content_parts = []
        self.in_main_content = False
        self.depth = 0
        
    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        
        # Look for the main content areas
        if tag == "div" and attr_dict.get("class") == "main":
            self.in_main_content = True
            self.depth = 1
            return
            
        if self.in_main_content and self.depth > 0:
            # Build clean tag
            if attrs:
                clean_attrs = []
                for name, value in attrs:
                    # Only keep essential attributes for EPUB
                    if name in ["id", "class", "alt", "src", "href", "title"]:
                        clean_attrs.append(f'{name}="{value}"')
                
                if clean_attrs:
                    self.content_parts.append(f'<{tag} {" ".join(clean_attrs)}>')
                else:
                    self.content_parts.append(f'<{tag}>')
            else:
                self.content_parts.append(f'<{tag}>')
            
            self.depth += 1
    
    def handle_endtag(self, tag):
        if self.in_main_content:
            if self.depth > 1:
                self.content_parts.append(f'</{tag}>')
                self.depth -= 1
            elif self.depth == 1 and tag == "div":
                self.in_main_content = False
                self.depth = 0
    
    def handle_data(self, data):
        if self.in_main_content and self.depth > 0:
            # Clean up whitespace but preserve intentional spacing
            cleaned_data = re.sub(r'\s+', ' ', data)
            if cleaned_data.strip():
                self.content_parts.append(cleaned_data)
    
    def get_clean_content(self):
        return ''.join(self.content_parts).strip()


def create_epub3_compliant_content(raw_content, chapter_title):
    """
    Transform raw J-Novel Club content into EPUB3 compliant XHTML.
    """
    # Continue with existing logic...
    if not raw_content or raw_content.strip() == "":
        return create_fallback_content(chapter_title)
    
    # Check if content is already EPUB3 compliant
    if is_already_epub3_compliant(raw_content):
        # Extract just the section content from the compliant EPUB3 document
        section_match = re.search(
            r'<section[^>]*epub:type="bodymatter chapter"[^>]*>(.*?)</section>',
            raw_content,
            re.DOTALL | re.IGNORECASE
        )
        if section_match:
            section_content = section_match.group(1).strip()
            # Return just the section content - let ebooklib handle document structure
            return section_content
        else:
            # Try extracting body content instead
            body_match = re.search(
                r'<body[^>]*>(.*?)</body>',
                raw_content,
                re.DOTALL | re.IGNORECASE
            )
            if body_match:
                body_content = body_match.group(1).strip()
                return body_content
            # Fall through to normal processing if extraction fails
    
    # Parse and extract main content
    parser = ContentHTMLParser()
    try:
        parser.feed(raw_content)
        clean_content = parser.get_clean_content()
        print(f"DEBUG: Parser extracted content length: {len(clean_content)}")
    except Exception as e:
        print(f"DEBUG: Parser failed with error: {e}")
        # If parsing fails, fall back to regex extraction
        clean_content = ""
    
    # If no content found using parser, fall back to regex extraction
    if not clean_content:
        print("DEBUG: Parser found no content, trying regex extraction...")
        # Look for content between main div tags
        main_content_match = re.search(
            r'<div[^>]*class="main"[^>]*>(.*?)</div>',
            raw_content,
            re.DOTALL | re.IGNORECASE
        )
        if main_content_match:
            clean_content = main_content_match.group(1)
            print(f"DEBUG: Regex found main div content length: {len(clean_content)}")
        else:
            print("DEBUG: No main div found, trying other patterns...")
            # Look for other common content containers
            content_patterns = [
                r'<div[^>]*class="[^"]*content[^"]*"[^>]*>(.*?)</div>',
                r'<article[^>]*>(.*?)</article>',
                r'<main[^>]*>(.*?)</main>',
                r'<body[^>]*>(.*?)</body>',
            ]
            
            for i, pattern in enumerate(content_patterns):
                match = re.search(pattern, raw_content, re.DOTALL | re.IGNORECASE)
                if match:
                    clean_content = match.group(1)
                    print(f"DEBUG: Pattern {i} found content length: {len(clean_content)}")
                    break
            
            # Last resort: use the raw content
            if not clean_content:
                print("DEBUG: No patterns matched, using raw content as fallback")
                clean_content = raw_content
    
    # Clean up the content more thoroughly
    clean_content = re.sub(r'<!--.*?-->', '', clean_content, flags=re.DOTALL)  # Remove comments
    clean_content = re.sub(r'<script.*?</script>', '', clean_content, flags=re.DOTALL | re.IGNORECASE)  # Remove scripts
    clean_content = re.sub(r'<style.*?</style>', '', clean_content, flags=re.DOTALL | re.IGNORECASE)  # Remove inline styles
    clean_content = re.sub(r'<meta[^>]*>', '', clean_content, flags=re.IGNORECASE)  # Remove meta tags
    clean_content = re.sub(r'<link[^>]*>', '', clean_content, flags=re.IGNORECASE)  # Remove link tags
    clean_content = re.sub(r'<head.*?</head>', '', clean_content, flags=re.DOTALL | re.IGNORECASE)  # Remove head
    clean_content = re.sub(r'<!DOCTYPE[^>]*>', '', clean_content, flags=re.IGNORECASE)  # Remove DOCTYPE
    clean_content = re.sub(r'<\?xml[^>]*\?>', '', clean_content, flags=re.IGNORECASE)  # Remove XML declaration
    clean_content = re.sub(r'<html[^>]*>', '', clean_content, flags=re.IGNORECASE)  # Remove html opening tag
    clean_content = re.sub(r'</html>', '', clean_content, flags=re.IGNORECASE)  # Remove html closing tag
    clean_content = re.sub(r'<body[^>]*>', '', clean_content, flags=re.IGNORECASE)  # Remove body opening tag
    clean_content = re.sub(r'</body>', '', clean_content, flags=re.IGNORECASE)  # Remove body closing tag
    clean_content = re.sub(r'\s+', ' ', clean_content)  # Normalize whitespace
    clean_content = clean_content.strip()
    
    # Fix common XHTML issues for better EPUB3 compliance
    clean_content = fix_xhtml_compliance(clean_content)
    
    # Ensure we have some content
    if not clean_content or clean_content.isspace():
        clean_content = f"<p>Chapter: {chapter_title}</p>"
    
    # Escape the chapter title for XML
    safe_chapter_title = (chapter_title
                         .replace('&', '&amp;')
                         .replace('<', '&lt;')
                         .replace('>', '&gt;')
                         .replace('"', '&quot;')
                         .replace("'", '&apos;'))
    
    # Create properly structured EPUB3 XHTML
    epub3_content = f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head>
    <title>{safe_chapter_title}</title>
    <link href="book.css" rel="stylesheet" type="text/css"/>
</head>
<body>
    <section epub:type="bodymatter chapter">
        {clean_content}
    </section>
</body>
</html>'''
    
    return epub3_content


def is_already_epub3_compliant(content):
    """
    Check if content is already EPUB3 compliant and doesn't need processing.
    
    Args:
        content (str): Raw content to check
        
    Returns:
        bool: True if content appears to be EPUB3 compliant
    """
    if not content:
        return False
    
    # Check for EPUB3 markers
    has_xml_declaration = '<?xml' in content
    has_xhtml_doctype = 'XHTML 1.1' in content or 'xhtml11' in content
    has_epub_namespace = 'xmlns:epub="http://www.idpf.org/2007/ops"' in content
    has_section_with_epub_type = 'epub:type=' in content
    
    # If it has most EPUB3 markers, consider it compliant
    compliance_score = sum([
        has_xml_declaration,
        has_xhtml_doctype, 
        has_epub_namespace,
        has_section_with_epub_type
    ])
    
    return compliance_score >= 3  # Require at least 3 out of 4 markers


def create_fallback_content(chapter_title):
    """Create fallback EPUB3 content when no content is available."""
    safe_chapter_title = (chapter_title
                         .replace('&', '&amp;')
                         .replace('<', '&lt;')
                         .replace('>', '&gt;')
                         .replace('"', '&quot;')
                         .replace("'", '&apos;'))
    
    return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head>
    <title>{safe_chapter_title}</title>
    <link href="book.css" rel="stylesheet" type="text/css"/>
</head>
<body>
    <section epub:type="bodymatter chapter">
        <h1>{safe_chapter_title}</h1>
        <p>Content could not be loaded for this chapter.</p>
    </section>
</body>
</html>'''


def fix_xhtml_compliance(content):
    """
    Fix common XHTML compliance issues to improve EPUB3 compatibility.
    
    Args:
        content (str): HTML content to fix
        
    Returns:
        str: XHTML compliant content
    """
    # Fix self-closing tags (XHTML requires proper self-closing format)
    content = re.sub(r'<br\s*>', '<br/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<hr\s*>', '<hr/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<img([^>]*?)(?<!/)>', r'<img\1/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<input([^>]*?)(?<!/)>', r'<input\1/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<area([^>]*?)(?<!/)>', r'<area\1/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<base([^>]*?)(?<!/)>', r'<base\1/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<col([^>]*?)(?<!/)>', r'<col\1/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<embed([^>]*?)(?<!/)>', r'<embed\1/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<source([^>]*?)(?<!/)>', r'<source\1/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<track([^>]*?)(?<!/)>', r'<track\1/>', content, flags=re.IGNORECASE)
    content = re.sub(r'<wbr([^>]*?)(?<!/)>', r'<wbr\1/>', content, flags=re.IGNORECASE)
    
    # Fix attribute quotes (XHTML requires all attributes to be quoted)
    content = re.sub(r'(\w+)=([^"\s>]+)', r'\1="\2"', content)
    
    # Convert HTML5 semantic elements to div with appropriate classes for better compatibility
    content = re.sub(r'<(header|footer|nav|aside|main)([^>]*)>', r'<div class="\1"\2>', content, flags=re.IGNORECASE)
    content = re.sub(r'</(header|footer|nav|aside|main)>', r'</div>', content, flags=re.IGNORECASE)
    
    # Convert HTML5 article/section to div if not already handled
    content = re.sub(r'<article([^>]*)>', r'<div class="article"\1>', content, flags=re.IGNORECASE)
    content = re.sub(r'</article>', r'</div>', content, flags=re.IGNORECASE)
    
    # Remove any remaining style attributes that might cause issues
    content = re.sub(r'\s*style="[^"]*"', '', content, flags=re.IGNORECASE)
    
    # Remove any data-* attributes that might not be needed
    content = re.sub(r'\s*data-[^=]*="[^"]*"', '', content, flags=re.IGNORECASE)
    
    # Clean up any double spaces that might have been introduced
    content = re.sub(r'\s+', ' ', content)
    
    return content.strip()


def output_epub(output_filepath, book_details: BookDetails, style_css_path=None):
    lang = "en"
    book = epub.EpubBook()
    book.set_identifier(book_details.identifier)
    book.set_title(book_details.title)
    book.set_language(lang)
    book.add_author(book_details.author)
    book.add_metadata("DC", "description", book_details.description)
    book.add_metadata("DC", "publisher", "J-Novel Club (generated)")
    book.add_metadata("DC", "subject", "Light Novel")
    if not book_details.complete:
        book.add_metadata("DC", "subject", "partial")
    for tag in book_details.tags:
        book.add_metadata("DC", "subject", tag)

    # metadata for series GH issue #9
    collection_meta = book_details.collection
    book.add_metadata(
        "OPF",
        "belongs-to-collection",
        collection_meta.collection_title,
        {"property": "belongs-to-collection", "id": collection_meta.collection_id},
    )
    book.add_metadata(
        "OPF",
        "collection-type",
        "series",
        {"property": "collection-type", "refines": f"#{collection_meta.collection_id}"},
    )

    book.add_metadata(
        "OPF",
        "group-position",
        str(collection_meta.position),
        {"property": "group-position", "refines": f"#{collection_meta.collection_id}"},
    )

    if book_details.cover_image:
        content = book_details.cover_image.content
        # in case cover image also present in content, use the file name
        # (same URL => same local filename or cover.jpg (renamed in core.py))
        cover_image_filename = book_details.cover_image.local_filename
    else:
        # the lib handles that semi-gracefully (doesn't crash)
        # may look broken in epub reader
        # TODO handle problem with missing cover => use dummy jpeg
        content = None
        # dummy file name
        cover_image_filename = "cover.jpg"

    # TODO why not True ? check
    book.set_cover(cover_image_filename, content, False)

    style = get_css(style_css_path)

    css = epub.EpubItem(
        uid="style", file_name="book.css", media_type="text/css", content=style
    )
    book.add_item(css)

    # TODO cf why not True ? above
    cover_page = epub.EpubHtml(title="Cover", file_name="cover.xhtml", lang=lang)
    cover_page.content = f'<img src="{cover_image_filename}" alt="cover" />'
    cover_page.add_item(css)
    book.add_item(cover_page)

    image: Image
    for image in book_details.images:
        # do not add if already added through cover or problems when writing:
        # "Duplicate name" warning from epublib + maybe issue in the epub zip structure
        if image.local_filename == cover_image_filename:
            continue
        img = epub.EpubImage()
        img.file_name = image.local_filename
        # TODO always ? check ?
        img.media_type = "image/jpeg"
        img.content = image.content
        book.add_item(img)

    chapters = []
    for i, content in enumerate(book_details.contents):
        chapter_title = book_details.toc[i]
        
        # Create EPUB3 compliant XHTML content
        epub3_content = create_epub3_compliant_content(content, chapter_title)
        
        c = epub.EpubHtml(
            title=chapter_title, file_name=f"chap_{i}.xhtml", lang=lang
        )
        # Set the content (either extracted section content or processed content)
        c.content = epub3_content.encode("utf-8")
        c.add_item(css)
        book.add_item(c)
        chapters.append(c)

    book.toc = chapters

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    book.spine = [cover_page, "nav", *chapters]

    epub.write_epub(output_filepath, book, {})


def create_fallback_content(chapter_title):
    """Create fallback EPUB3 content when no content is available."""
    safe_chapter_title = (chapter_title
                         .replace('&', '&amp;')
                         .replace('<', '&lt;')
                         .replace('>', '&gt;')
                         .replace('"', '&quot;')
                         .replace("'", '&apos;'))
    
    return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head>
    <title>{safe_chapter_title}</title>
    <link href="book.css" rel="stylesheet" type="text/css"/>
</head>
<body>
    <section epub:type="bodymatter chapter">
        <h1>{safe_chapter_title}</h1>
        <p>Content could not be loaded for this chapter.</p>
    </section>
</body>
</html>'''
