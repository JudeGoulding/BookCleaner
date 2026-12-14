
import sys
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from calibre.ebooks.oeb.polish.container import get_container


def main():
    if len(sys.argv) < 2:
        print("Usage: calibre-debug test_unpacker.py <path-to-epub>")
        return 1

    book_path = Path(sys.argv[1]).expanduser().resolve()

    if not book_path.is_file():
        print(f"Error: File not found: {book_path}")
        return 1

    if book_path.suffix.lower() != ".epub":
        print("Error: Please supply an EPUB file.")
        return 1

    try:
        container = get_container(str(book_path), tweak_mode=True)

        print(f"\nOpened: {book_path.name}\n")

        html_files = []
        css_files = []
        opf_files = []

        for name in container.name_path_map:
            if name.lower().endswith((".html", ".htm", ".xhtml")):
                html_files.append(name)
            elif name.lower().endswith(".css"):
                css_files.append(name)
            elif name.lower().endswith(".opf"):
                opf_files.append(name)


        print(f"HTML/XHTML files ({len(html_files)}):")
        for name in html_files:
            print(f"  {name}")

        print(f"\nCSS files ({len(css_files)}):")
        for name in css_files:
            print(f"  {name}")

        print(f"\nOPF files ({len(opf_files)}):")
        for name in opf_files:
            print(f"  {name}")

        for item in container.spine_iter:
            print(f"\nSpine item: {item[1]}")

        for name in html_files:
            try:
                content = container.raw_data(name)
                print(f"\nContent of {name}:\n")
                print(content[:500])  # Print first 500 characters
                
                print("Total Word count:", len(re.findall(r'\w+', content)))

                # Get Chapter(s)
                # Normalise content to remove whitespace and newlines for easier parsing
                content = re.sub(r'\s+', ' ', content)
                tree = ET.fromstring(content)
                # Get all h3 elements from content
                h3_elements = tree.findall('.//{http://www.w3.org/1999/xhtml}h3')
                chapters = [''.join(h3.itertext()).strip() for h3 in h3_elements]
                print("Chapters found:", chapters)


            except Exception as error:
                print(f"Failed to read {name}: {error}")

    except Exception as error:
        print(f"Failed to open EPUB: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())


# calibreclass(3|25)" id="cfs_[0-9]{4}"\>(.+?)[\n\<]