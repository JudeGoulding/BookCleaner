import os
import sys
from pathlib import Path
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from calibre.ebooks.oeb.polish.container import get_container

# run with clear; and calibre-debug ./tests/test_unpacker.py ./tests/fixtures/TestBook.epub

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
        
        '''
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
        '''
        try:
            n = 0
            chapter_list = []
            next_chapt = toc_ch_list[n]


            current_chapter_content = []
            current_chapter = ["Preface", "Unknown"]
            current_chapter_file = ""

            for item, name, linear in container.spine_iter:
                content = container.raw_data(name)
                root = ET.fromstring(content)

                parent_map = {
                    child: parent
                    for parent in root.iter()
                    for child in parent
                }

                for element in root.iter():
                    # if it is a new chapter, update the counters to follow
                    # it must also have the nav element of the chapter in the TOC
                    # It has a link fragment if it is in the same file
                    # Therefore when a file ends some things need to be reset and it needs to look for something else
                        next_link = next_chapt[1].split('#')[-1] if '#' in next_chapt[1] else "Start of File"
                        next_file = next_chapt[1].split('#')[0] if '#' in next_chapt[1] else next_chapt[1]

                        if next_file == name and (
                            element.get('id') == next_link
                            or (next_link == "Start of File" and ''.join(element.itertext()).strip() == next_chapt[0])
                        ):
                           
                            # Start of paragraph, start adding content to a counter
                            # Add previous chapter & counter to the list, if there was one
                            if len(current_chapter) != 0:
                                chapter_list.append([current_chapter[0], current_chapter_content])
                                print(f"Finished chapter {current_chapter[0]}, Next {next_chapt[0]}")
                                print(f"Collected {len(current_chapter_content)} items")
                            
                            current_chapter = next_chapt
                            current_chapter_file = current_chapter[1].split('#')[0] if '#' in current_chapter[1] else current_chapter[1]
                            current_chapter_content = [] # wipe the counter now it has been saved


                            print("MATCHED ELEMENT:", element.tag)
                            print("ID:", element.get('id'))
                            print("TEXT:", repr(''.join(element.itertext())))

                            n += 1
                            if n >= len(toc_ch_list):
                                next_chapt = ["None", "None"]
                            else:
                                next_chapt = toc_ch_list[n]


                            print(f"TOC index: {n}")
                            print(f"Next chapter: {next_chapt}")
                            print(f"Current file: {name}") 

                            print(f"Starting chapter {current_chapter[0]}")
                        
                        
                        else:
                            # append paragraph or image elements to chapter_content 
                            if (element.text and element.text.strip()) or element.tag.endswith('img'):
                                #Check the parent isnt' the title heading
                                current_chapter_content.append(element)
                            
                            '''
                            elif element.tag.endswith('img'):
                                # Take it if it isnt already in a parent p
                                parent = parent_map.get(element)
                                if not parent.tag.endswith('p'):
                                    current_chapter_content.append(element)

                            '''

                # at the end of the file add the final chapter and content to list
                # Add previous chapter & counter to the list, if there was one
            if len(current_chapter) != 0:
                chapter_list.append([current_chapter[0], current_chapter_content])
            
            print(f"Finished chapter {current_chapter[0]}, Finished book")

            for chapter in chapter_list:
                print(
                    f"Chapter: {chapter[0]}, "
                    f"Elements collected: {len(chapter[1])}"
                )

            

        # Now I can iterate through them and make a report or corrections
        # Current corrections I want are, in order or processing:
        # - Remove all trailing or leading whitespace from paragraph contents -> .strip()
        # - Remove whitespace between a letter and the next punctuation: "Thanks !" -> "Thanks!"
        # - Remove whitespace between adjacent punctuation: ". . ." -> "..."
        # - Add a space between punctuation and the next letter, unless there is a number either side
        # - if p ends without punctuation, except ';' and ',', then join it to the next one: It's  </p><p> the best way... -> It's the best way
        # - Remove whitespace after a quotation mark is opened or closed, closed should start a new p " Thanks!" And.. -> "Thanks!"</p><p>And...
        

        # If letter at the end of the p then merge with the next, preserving formatting and whitespace

            for chapter_cleaning_counter in chapter_list:
                
                
                cleaned_content = []

                # Do each one individually and clean up into a singal loop later
                print(f"Cleaning chapter {chapter_cleaning_counter[0]}")
                merge_temp = ""
                for dirty_index, dirty in enumerate(chapter_cleaning_counter[1]):
                    clean = None
                    if dirty.get('href'):
                        clean = dirty # Don't mess with the links but still keep them
                    
                    elif dirty.text:
                        clean = ET.Element("p")
                        clean.text = dirty.text
                        # handle join before further processing
                        if merge_temp != "":
                            clean.text = merge_temp + dirty.text
                            merge_temp = ""

                        # if ends with a letter or number on its own then hold it for merging with the next?
                        # Also check if the next paragraph needs to be merged into this one, if it starts with just an " without a space
                    
                        is_last_element = dirty_index >= len(chapter_cleaning_counter[1]) - 1
                        if not is_last_element:
                            next_element = chapter_cleaning_counter[1][dirty_index+1]
                            next_element_merge_up = False
                            next_element_text = next_element.text if next_element.text else "None"

                            if (dirty.text[-1].isalnum() or dirty.text[-1] == ' ' or dirty.text[-1] == ',') or next_element_text.startswith(('"', '"/n')):
                                #print(f"{dirty.text}\nNeeds to be merged")
                                merge_temp = dirty.text
                                dirty.text = "-MERGED-"
                                #chapter_cleaning_counter[1].remove(dirty)
                            
                    if dirty.text != "-MERGED-" and clean != None and not dirty.tag.endswith("img"):
                        clean.text = clean.text.strip()
                        cleaned_content.append(clean)
                    elif dirty.tag.endswith("img"):
                        cleaned_content.append(dirty) # Keep image tags they are fine on their own
                chapter_cleaning_counter[1] = cleaned_content

                # Check first element, remove if it matches the heading. Remove the heading from the front otherwise
                first_p = chapter_cleaning_counter[1][0]
                ch_name = chapter_cleaning_counter[0]
                if first_p.text == ch_name:
                    chapter_cleaning_counter[1] = chapter_cleaning_counter[1][1:]
                elif first_p.text.casefold().startswith(ch_name.casefold()):
                    chapter_cleaning_counter[1][0].text = chapter_cleaning_counter[1][0].text[len(ch_name):].strip()
                
                heading = ET.Element("h1")
                heading.text = chapter_cleaning_counter[0]
                chapter_cleaning_counter[1].insert(0, heading)
            try:
                os.mkdir("./outputs", True)
            except FileExistsError: 
                print("Folder esits, skipping creation")
            for chapter_index, chapter_counter in enumerate(chapter_list):
                with open(f"outputs/Ch{chapter_index:04d} -- {chapter_counter[0]}.xhtml", "w", encoding="utf-8") as output:
                        with redirect_stdout(output):
                            print(f"Chapter {chapter_counter[0].upper()}")
                            print(chapter_counter[0], len(chapter_counter[1]))

                            #print("<body>")
                            #for element in chapter_counter[1]:
                                #print(ET.tostring(element, encoding="unicode"))
                            #print("</body>")
                            cleaned_body = ET.Element("body")
                            cleaned_body.extend(chapter_counter[1])
                            ET.indent(cleaned_body)
                            print(ET.tostring(cleaned_body, encoding="unicode"))

            '''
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
            '''
        except Exception as error:
            print(f"Failed to process report:{error}")

    except Exception as error:
        print(f"Failed to open EPUB: {error}")
        return 1
    return 0


    
if __name__ == "__main__":
    sys.exit(main())


# calibreclass(3|25)" id="cfs_[0-9]{4}"\>(.+?)[\n\<]