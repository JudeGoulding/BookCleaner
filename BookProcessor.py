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
def BookProcess(book_path):

    try:
        container = get_container(str(book_path), tweak_mode=True)


        # Get Chapter(s)
        toc_ch_list = getTOCList(container)
        
        # Get chapter contents into list
        chapters_list = getChapterContents(container, toc_ch_list) # [chapter_name, [chapter content]]

        # Now I can iterate through them and make a report or corrections
        # Current corrections I want are, in order or processing:
        # [x] Remove all trailing or leading whitespace from paragraph contents -> .strip()
        # [ ] Remove whitespace between a letter and the next punctuation: "Thanks !" -> "Thanks!"
        # [ ] Remove whitespace between adjacent punctuation: ". . ." -> "..."
        # [/] Add a space between punctuation and the next letter, unless there is a number either side
        # [x] if p ends without punctuation, except ';' and ',', then join it to the next one It's  </p><p> the best way... -> It's the best way
        # [/] Remove whitespace after a quotation mark is opened or closed, closed should start a new p " Thanks!" And.. -> "Thanks!"</p><p>And...
        
        for chapter in chapter_list:
            chapter[1] = cleanChapterBody(chapter) #This is noe a <body> rather than a list of elements

            # Make a new epub
            # Process each into an XHTML file
            # Regenerate Contents page

                
    except Exception as error:
            print(f"Failed to open EPUB: {error}")
            return 1

# Takes a container and returns a list of chapters where each has:
# [chapter name, source file, navpoint link fragment]
def getTOCList(container):
    # open toc.ncx and extract napvoint labels and content src
    toc_path = container.name_path_map.get("toc.ncx")
    toc_ch_list = [] # Name, filename, link target
    if toc_path:
        namespace = {'ncx': 'http://www.daisy.org/z3986/2005/ncx/'}
        toc_root, toc_parent_map = getRootElementAndParentMap(container, "toc.ncx")
        
        # .iter is every single element in the file, not just the direct children
        for element in toc_root.iter():
            if element.tag.endswith('navPoint'):
                # Get the text from the navLabel element
                label_element = element.find("ncx:navLabel/ncx:text", namespace)
                label = label_element.text
                
                # Get content src from the navPoint element
                content = element.find("ncx:content", namespace)
                content_src = content.get('src').split('#')
                fragment = content_src[-1] if '#' in content.get('src') else "NONE"
                
                # print(f"Label: {label}, Content src: {fragment}")
                toc_ch_list.append((label, content_src[0], fragment))
    return toc_ch_list

# Takes Container and Filename, returns root element and a map of the tree
# where each element has a parent attached and each parent has a list of children in order
def getRootElementAndParentMap(container, filename):
    content = container.raw_data(filename)
    root = ET.fromstring(content)
    parent_map = {
                    child: parent
                    for parent in content.iter()
                    for child in parent
                }
    return root, parent_map

# Takes a container and a [name, file, link] chapter list
# returns a list of cleaned chapters:
# [heading, [element, ....]]
def getChapterContents(container, toc_ch_list):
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
                    
                    current_chapter = next_chapt
                    current_chapter_file = current_chapter[1].split('#')[0] if '#' in current_chapter[1] else current_chapter[1]
                    current_chapter_content = [] # wipe the counter now it has been saved

                    n += 1
                    if n >= len(toc_ch_list):
                        next_chapt = ["None", "None"]
                    else:
                        next_chapt = toc_ch_list[n]                        
                
                else:
                    # append paragraph or image elements to chapter_content 
                    if (element.text and element.text.strip()) or element.tag.endswith('img'):
                        #Check the parent isnt' the title heading
                        current_chapter_content.append(element)

        # at the end of the file add the final chapter and content to list
        # Add previous chapter & counter to the list, if there was one
    if len(current_chapter) != 0:
        chapter_list.append([current_chapter[0], current_chapter_content])
    return chapter_list

def cleanChapterBody(chapter_cleaning_counter):
    
    cleaned_content = getChapterContents(chapter_cleaning_counter)

    # Check first element, remove if it matches the heading. Remove the heading from the front otherwise
    first_p = cleaned_content[0]
    ch_name = chapter_cleaning_counter[0]
    if first_p.text == ch_name:
        cleaned_content = cleaned_content[1:]
    elif first_p.text.casefold().startswith(ch_name.casefold()):
        cleaned_content[0].text = cleaned_content[0].text[len(ch_name):].strip()
    
    heading = ET.Element("h1")
    heading.text = chapter_cleaning_counter[0]
    cleaned_content.insert(0, heading)

    cleaned_body = ET.Element("body")
    cleaned_body.extend(cleaned_content) # --- Remember to use ET.indent(body) when writing to a file ---
    return cleaned_body

def getCleanChapterContent(chapter_cleaning_counter):
    cleaned_content = []

    merge_temp = ""
    for dirty_index, dirty in enumerate(chapter_cleaning_counter[1]):
        clean = None
        # Skip text with a link, like contents pages and indexes
        # Keep images since they will fail the following text test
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
                    merge_temp = dirty.text
                    dirty.text = "-MERGED-"

        if dirty.text != "-MERGED-" and clean != None and not dirty.tag.endswith("img"):
            clean.text = clean.text.strip()
            cleaned_content.append(clean)
        elif dirty.tag.endswith("img"):
            cleaned_content.append(dirty) # Keep image tags they are fine on their own
    return cleaned_content

book_path = Path(sys.argv[1]).expanduser().resolve()

if not book_path.is_file():
        print(f"Error: File not found: {book_path}")


BookProcess(book_path)