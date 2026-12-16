
import sys
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from calibre.ebooks.oeb.polish.container import get_container

def printChildren(element, n=0, link_targets=None):
    if link_targets is None:
        link_targets = set()

    # Get element information
    element_id = element.get('id')
    element_class = element.get('class')
    text_preview = ' '.join((element.text or '').split())[:50]

    # Highlight chapter link targets
    marker = " <<< LINK TARGET" if element_id in link_targets else ""

    # Build the output
    indent = " " * (n * 2)
    details = f"{element.tag}"

    if element_id:
        details += f" id='{element_id}'"

    if element_class:
        details += f" class='{element_class}'"

    if text_preview:
        details += f" | text: {text_preview!r}"

    print(f"{indent}{details}{marker}")

    # Recursively print immediate children
    children = list(element)

    if not children:
        return

    for child in children:
        printChildren(child, n + 1, link_targets)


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
        
        print("\n")

        # Get Chapter(s)
        # open toc.ncx and extract napvoint labels and content src
        toc_path = container.name_path_map.get("toc.ncx")
        toc_ch_list = []
        if toc_path:
            namespace = {'ncx': 'http://www.daisy.org/z3986/2005/ncx/'}
            toc_content = container.raw_data("toc.ncx")
            toc_root = ET.fromstring(toc_content)
            for element in toc_root.iter():
                if element.tag.endswith('navPoint'):
                    # Get the text from the navLabel element
                    label_element = element.find("ncx:navLabel/ncx:text", namespace)
                    label = label_element.text
                    
                    # Get content src from the navPoint element
                    content = element.find("ncx:content", namespace)
                    content_src = content.get('src')
                    fragment = content_src.split('#')[-1] if '#' in content_src else "Start of File"
                    print(f"Label: {label}, Content src: {fragment}")
                    toc_ch_list.append((label, content_src))
        
        
        link_targets = {
            content_src.split('#', 1)[1]
            for label, content_src in toc_ch_list
            if '#' in content_src
        }
        
        
        try:
            n = 0
            for item, name, linear in container.spine_iter:
                    content = container.raw_data(name)
                    print(f"\nContent of {name}:\n")
                    
                    print("Total Word count:", len(re.findall(r'\w+', content)))
                    
                    root = ET.fromstring(content)
                    with open(f"epub_structure{n}.txt", "w", encoding="utf-8") as output:
                        with redirect_stdout(output):
                            printChildren(root, link_targets=link_targets)

                    n += 1
                    
                    
        except Exception as error:
            print(f"Failed to read {name}: {error}")

        try:
            return 1
            # I want to process the chapters in order, going directly to their source files
            # Use TOC to get the chapters in this file. I have the link target and exact names,
            # though they may be split up in the file.
            # Fetch each chapter and then the first 100 characters of it
            for chapter in toc_ch_list:
                # chapter[0]is the name and chapter[1] is the exactr path#link target
                chapter_file = chapter[1].split('#')[0]  # Get the file part of the chapter src
                chapter_link = chapter[1].split('#')[-1] if '#' in chapter[1] else None  # Get the link part of the chapter src
                # If the link is null then it is the first one in the file and we can search from the top

                # open chapter file
                working_file = container.raw_data(chapter_file)

                fragment_found = False
                chapter_text = ""
                chapter_text_end = ""
                chapter_element = None
                chapter_label = ""

                # Both branches will have a file and need a parent map
                chapter_content = ET.fromstring(working_file)
                parent_map = {
                    child: parent
                    for parent in chapter_content.iter()
                    for child in parent
                }
                
                if chapter_link:
                    chapter_element = next(
                    (element for element in chapter_content.iter()
                    if element.get('id') == chapter_link),
                    None
                )
                
                else:
                    chapter_element = next(
                    (element for element in chapter_content.iter()
                    if ''.join(element.itertext()).strip() == chapter[0].strip()),
                    None
                )

                if chapter_element is not None:
                    # Get the parent <Part> object and take the first 200 characters of the next text content
                    siblings = list(parent_map.get(chapter_element))
                    index = siblings.index(chapter_element)
                    next_sibling = siblings[index + 1] if index + 1 < len(siblings) else None
                    
                    chapter_text = ''.join(chapter_element.itertext()) + ''.join(next_sibling.itertext())
                    fragment_found = True
                    chapter_label = ''.join(chapter_element.itertext())
                

                        
                    # Extract the first 200 characters of the chapter text
                    # We are already in toc_ch_list
                    current_chapter_index = toc_ch_list.index(chapter)
                    next_chapter_index = current_chapter_index + 1
                    
                    # Get the last 200 characters of the chapter
                    # Chapters may not be in the same div or object, but they may be
                    # Check if we have reached the end of the file
                    if next_chapter_index == len(toc_ch_list): # The next chapter does not exist
                        parent = parent_map.get(chapter_element)
                        chapter_text_end = ''.join(parent.itertext())[-200:]
                    
                    else: # The next chapter does exist
                        next_chapter = toc_ch_list[next_chapter_index]
                        next_chapter_file = next_chapter[1].split('#')[0]  # Get the file part of the chapter src
                        next_chapter_link = next_chapter[1].split('#')[-1] if '#' in next_chapter[1] else None  # Get the link part of the chapter src
                        print(f"Current chapter: {chapter[0]} {chapter[1]}\n Next Chapter: {next_chapter[0]} {next_chapter[1]}")
                        

                        if (chapter_file != next_chapter_file or next_chapter_link == None) and chapter_link != None: # The next chapter exists but in the next file
                            parent = parent_map.get(chapter_element)
                            chapter_text_end = ''.join(parent.itertext())[-200:]
                        
                        else: # The next chapter exists and is in this file, therefore must have a fragment
                            next_chapter_element = next(
                            (element for element in chapter_content.iter()
                            if element.get('id') == next_chapter_link),
                            None
                            )
                            # Get the parent <Part> object and take the first 200 characters of the last text content
                            next_siblings = list(parent_map.get(next_chapter_element))
                            print("Next chapter file:", next_chapter_file)
                            print("Current chapter file:", chapter_file)
                            print("Next chapter link:", next_chapter_link)
                            print("Next chapter element:", next_chapter_element)
                            print("Next parent:", parent_map.get(next_chapter_element).tag)
                            print("Current element in next parent's children:", chapter_element in next_siblings)
                            next_index = siblings.index(next_chapter_element)
                            chapter_end_sibling = siblings[index - 1]
                            chapter_text_end = ''.join(chapter_end_sibling.itertext())


                # TOC Chapter name
                rpt_chapter_name = chapter[0]
                # source file
                rpt_chapter_file = chapter_file
                # link fragment
                rpt_chapter_link = chapter_link
                # Fragment found
                rpt_fragment_found = fragment_found
                # Extracted heading
                rpt_chapter_label = chapter_label.strip()

                # Match
                rpt_match = rpt_chapter_name.strip() == rpt_chapter_label.strip() if rpt_chapter_label else False
                # Extract first and last 200 characters of the chapter text
                rpt_extract = chapter_text[:200] + "...\n..." + chapter_text_end[-200:]

                print(f"\nChapter: {rpt_chapter_name}\n File: {rpt_chapter_file}\n Link: {rpt_chapter_link}\n Fragment Found: {rpt_fragment_found}\n Extracted Heading: {rpt_chapter_label}\n Match: {rpt_match}\n Extract: {rpt_extract}")

        except Exception as error:
            print(f"Failed to process report:{error}")

    except Exception as error:
        print(f"Failed to open EPUB: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())


# calibreclass(3|25)" id="cfs_[0-9]{4}"\>(.+?)[\n\<]