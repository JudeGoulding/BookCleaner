import sys
from pathlib import Path
import xml.etree.ElementTree as ET
from calibre.ebooks.oeb.polish.container import get_container

# Takes a book's path as input

# Take the currently opened book and unpack it
# Produce an ordered list of chapters that includes:
# - Title
# - Position indicator
# - Source Epub filename
# - Chapter link handle
# - Chapter's content

# Open the book

# Find chapters in TOC

# Move backwards through files and create list by removing the chapters already counted
# ^ avoids the need to search for the end of any given chapter

# Step through the content of each chapter and normalise the HTML internally to make it easier to work with
# One body with a title at the top and then paragraphs and content below, on the same level inside

# usage calibre-debug ./BookProcessor.py -- ./tests/fixtures/TestBook.epub

#### Open the book
def main():
    book_path = Path(sys.argv[1]).expanduser().resolve()

    if not book_path.is_file():
            print(f"Error: File not found: {book_path}")
            return 1

    try:
        container = get_container(str(book_path), tweak_mode=True)
    except Exception as error:
            print(f"Failed to open EPUB: {error}")
            return 1
