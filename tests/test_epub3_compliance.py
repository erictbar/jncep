"""
Test EPUB3 compliance improvements for generated EPUB files.
"""

import re
from jncep.epub import create_epub3_compliant_content, fix_xhtml_compliance


def test_epub3_compliant_content_structure():
    """Test that the EPUB3 content has proper structure."""
    raw_content = """
    <div class="main">
        <p>This is a test chapter content.</p>
        <p>With some more content.</p>
    </div>
    """
    chapter_title = "Test Chapter"
    
    result = create_epub3_compliant_content(raw_content, chapter_title)
    
    # Check for proper XML declaration
    assert result.startswith('<?xml version="1.0" encoding="utf-8"?>')
    
    # Check for proper DOCTYPE
    assert '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN"' in result
    
    # Check for proper namespace declarations
    assert 'xmlns="http://www.w3.org/1999/xhtml"' in result
    assert 'xmlns:epub="http://www.idpf.org/2007/ops"' in result
    
    # Check for proper section with epub:type
    assert '<section epub:type="bodymatter chapter">' in result
    
    # Check that content is preserved
    assert 'This is a test chapter content.' in result
    assert 'With some more content.' in result


def test_fix_xhtml_compliance():
    """Test XHTML compliance fixes."""
    content = """
    <p>Test content with <br> and <img src="test.jpg" alt="test"> elements.</p>
    <div style="color: red;" data-id="123">Styled content</div>
    """
    
    result = fix_xhtml_compliance(content)
    
    # Check that self-closing tags are properly formatted
    assert '<br/>' in result
    assert '<img src="test.jpg" alt="test"/>' in result
    
    # Check that style attributes are removed
    assert 'style=' not in result
    
    # Check that data attributes are removed
    assert 'data-id=' not in result


def test_content_extraction_fallback():
    """Test that content extraction works with various HTML structures."""
    # Test with no main div
    content_without_main = """
    <body>
        <p>Content without main div.</p>
    </body>
    """
    
    result = create_epub3_compliant_content(content_without_main, "Test")
    assert 'Content without main div.' in result
    
    # Test with article tag
    content_with_article = """
    <article>
        <p>Content in article.</p>
    </article>
    """
    
    result = create_epub3_compliant_content(content_with_article, "Test")
    assert 'Content in article.' in result


def test_title_escaping():
    """Test that chapter titles are properly escaped for XML."""
    raw_content = '<div class="main"><p>Test content</p></div>'
    chapter_title = 'Chapter with "quotes" & ampersands < > symbols'
    
    result = create_epub3_compliant_content(raw_content, chapter_title)
    
    # Check that special characters are properly escaped in the title
    assert '&quot;quotes&quot;' in result
    assert '&amp;' in result
    assert '&lt;' in result
    assert '&gt;' in result


def test_empty_content_handling():
    """Test handling of empty or minimal content."""
    # Test with empty content
    result = create_epub3_compliant_content("", "Empty Chapter")
    assert 'Chapter: Empty Chapter' in result
    
    # Test with whitespace only
    result = create_epub3_compliant_content("   \n\t   ", "Whitespace Chapter")
    assert 'Chapter: Whitespace Chapter' in result


if __name__ == "__main__":
    # Run basic tests
    test_epub3_compliant_content_structure()
    test_fix_xhtml_compliance()
    test_content_extraction_fallback()
    test_title_escaping()
    test_empty_content_handling()
    print("All EPUB3 compliance tests passed!")