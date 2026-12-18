import sys
from pathlib import Path
import xml.etree.ElementTree as ET
from calibre.ebooks.oeb.polish.container import get_container
from calibre.ebooks.oeb.polish.toc import from_xpaths, commit_toc
from calibre.ebooks.oeb.polish.pretty import pretty_all

# Takes a book's path as input
# usage calibre-debug ./BookProcessor.py -- ./tests/fixtures/TestBook.epub


#### Open the book
def BookProcess(book_path):
    container = get_container(str(book_path), tweak_mode=True)

    # Get Chapter(s)
    # open toc.ncx and extract napvoint labels and content src
    toc_path = container.name_path_map.get("toc.ncx")
    toc_ch_list = []
    if toc_path:
        namespace = {"ncx": "http://www.daisy.org/z3986/2005/ncx/"}
        toc_content = container.raw_data("toc.ncx")
        toc_root = ET.fromstring(toc_content)
        for element in toc_root.iter():
            if element.tag.endswith("navPoint"):
                # Get the text from the navLabel element
                label_element = element.find("ncx:navLabel/ncx:text", namespace)
                label = label_element.text

                # Get content src from the navPoint element
                content = element.find("ncx:content", namespace)
                content_src = content.get("src")
                toc_ch_list.append((label, content_src))

    n = 0
    chapter_list = []
    next_chapt = toc_ch_list[n]

    current_chapter_content = []
    current_chapter = ["Preface", "Unknown"]

    for item, name, linear in container.spine_iter:
        content = container.raw_data(name)
        root = ET.fromstring(content)

        for element in root.iter():
            # if it is a new chapter, update the counters to follow
            # it must also have the nav element of the chapter in the TOC
            # It has a link fragment if it is in the same file
            # Therefore when a file ends some things need to be reset 
            # and it needs to look for something else
            next_link = (
                next_chapt[1].split("#")[-1]
                if "#" in next_chapt[1]
                else "Start of File"
            )
            next_file = (
                next_chapt[1].split("#")[0] if "#" in next_chapt[1] else next_chapt[1]
            )

            if next_file == name and (
                element.get("id") == next_link
                or (
                    next_link == "Start of File"
                    and "".join(element.itertext()).strip() == next_chapt[0]
                )
            ):
                # Start of paragraph, start adding content to a counter
                # Add previous chapter & counter to the list, if there was one
                if len(current_chapter) != 0:
                    chapter_list.append([current_chapter[0], current_chapter_content])

                current_chapter = next_chapt
                current_chapter_content = []  # wipe the counter now it has been saved

                n += 1
                if n >= len(toc_ch_list):
                    next_chapt = ["None", "None"]
                else:
                    next_chapt = toc_ch_list[n]

            else:
                # append paragraph or image elements to chapter_content
                if (element.text and element.text.strip()) or element.tag.endswith(
                    "img"
                ):
                    # Check the parent isnt' the title heading
                    current_chapter_content.append(element)

        # at the end of the file add the final chapter and content to list
        # Add previous chapter & counter to the list, if there was one
    if len(current_chapter) != 0:
        chapter_list.append([current_chapter[0], current_chapter_content])

    # Now I can iterate through them and make a report or corrections
    # Current corrections I want are, in order or processing:
    # [x] Remove all trailing or leading whitespace from paragraph contents -> .strip()
    # [ ] Remove whitespace between a letter and the next punctuation: "Thanks !" -> "Thanks!"
    # [ ] Remove whitespace between adjacent punctuation: ". . ." -> "..."
    # [/] Add a space between punctuation and the next letter, unless there is a number either side
    # [x] if p ends without punctuation, except ';' and ',', then join it to the next one:
    # It's  </p><p> the best way... -> It's the best way
    # [/] Remove whitespace after a quotation mark is opened or closed,
    # closed should start a new p " Thanks!" And.. -> "Thanks!"</p><p>And...

    # If letter at the end of the p then merge with the next, preserving formatting and whitespace

    for chapter_cleaning_counter in chapter_list:
        cleaned_content = []

        # Do each one individually and clean up into a singal loop later
        merge_temp = ""
        for dirty_index, dirty in enumerate(chapter_cleaning_counter[1]):
            clean = None
            if dirty.get("href"):
                # clean = dirty # Don't mess with the links but still keep them
                # Links will be broken so do nothing
                clean = None

            elif dirty.text:
                clean = ET.Element("p")
                clean.text = dirty.text
                # handle join before further processing
                if merge_temp != "":
                    clean.text = merge_temp + dirty.text
                    merge_temp = ""

                # if ends with a letter or number on its own then hold it for merging with the next?
                # Also check if the next paragraph needs to bemerged into this one, if it starts
                # with just an " without a space

                is_last_element = dirty_index >= len(chapter_cleaning_counter[1]) - 1
                if not is_last_element:
                    next_element = chapter_cleaning_counter[1][dirty_index + 1]
                    next_element_text = (
                        next_element.text if next_element.text else "None"
                    )

                    if (
                        dirty.text[-1].isalnum()
                        or dirty.text[-1] == " "
                        or dirty.text[-1] == ","
                    ) or next_element_text.startswith(('"', '"/n')):
                        merge_temp = dirty.text
                        dirty.text = "-MERGED-"

            if (
                dirty.text != "-MERGED-"
                and clean is not None
                and not dirty.tag.endswith("img")
            ):
                clean.text = clean.text.strip()
                cleaned_content.append(clean)
            elif dirty.tag.endswith("img"):
                cleaned_content.append(
                    dirty
                )  # Keep image tags they are fine on their own
        chapter_cleaning_counter[1] = cleaned_content

        # Check first element, remove if it matches the heading.
        # Remove the heading from the front otherwise
        first_p = chapter_cleaning_counter[1][0]
        ch_name = chapter_cleaning_counter[0]
        if first_p.text == ch_name:
            chapter_cleaning_counter[1] = chapter_cleaning_counter[1][1:]
        elif first_p.text.casefold().startswith(ch_name.casefold()):
            chapter_cleaning_counter[1][0].text = (
                chapter_cleaning_counter[1][0].text[len(ch_name) :].strip()
            )

    # remove old files
    for item in container.spine_iter:
        container.remove_item(item[1])

    # Create new files
    for chapter_index, chapter_counter in enumerate(chapter_list):
        ## Make correct structure:
        ns = "{http://www.w3.org/1999/xhtml}"
        # <?xml version="1.0" encoding="utf-8"?>
        # <html xmlns="http://www.w3.org/1999/xhtml">
        html_root = ET.Element(ns + "html")
        # <head>
        head = ET.Element(ns + "head")
        #     <title>Chapter One</title>
        title = ET.Element(ns + "title")
        title.text = chapter_counter[0].upper()
        head.append(title)
        #     <link rel="stylesheet" type="text/css" href="../stylesheet.css"/>
        stylesheet = ET.Element(ns + "link")
        stylesheet.set("rel", "stylesheet")
        stylesheet.set("type", "text/css")
        stylesheet.set("href", "../stylesheet.css")
        head.append(stylesheet)
        # </head>
        html_root.append(head)
        # <body>
        body = ET.Element(ns + "body")
        heading = ET.Element(ns + "h1")
        heading.text = chapter_counter[0]
        body.append(heading)
        body.extend(chapter_counter[1])
        #     <h1>Chapter One</h1>
        #     <p>First paragraph...</p>
        #     <p>Second paragraph...</p>
        # </body>
        # </html>
        html_root.append(body)

        ET.indent(html_root)

        xhtml_data = ET.tostring(html_root, encoding="utf-8", xml_declaration=True)

        # Add xhmtl data as new file
        container.add_file(
            f"Text/Ch{chapter_index:04d}{chapter_counter[0]}.xhtml",
            data=xhtml_data,
            media_type="application/xhtml+xml",
        )

    # regenerate Toc using the H1s in each file
    new_toc = from_xpaths(container, ["//h:h1"])
    commit_toc(container, new_toc)

    # I only have a few elements in my files so a new stylesheet
    # will clean up whatever was wrong with the old one
    default_style = """
    body {
        margin: 5%;
        padding: 0;
        font-family: "Georgia", "Times New Roman", serif;
        font-size: 1em;
        line-height: 1.6;
        color: #222222;
    }

    /* Chapter headings */
    h1 {
        font-family: "Georgia", "Times New Roman", serif;
        font-size: 1.8em;
        font-weight: bold;
        text-align: center;
        margin-top: 2em;
        margin-bottom: 2em;
        line-height: 1.2;
    }

    /* Paragraphs */
    p {
        margin: 0;
        text-align: justify;
        text-indent: 1.5em;
    }

    /* Don't indent the first paragraph after a chapter heading */
    h1 + p {
        text-indent: 0;
    }
    """
    css_path = "stylesheet.css"

    container.replace(css_path, default_style.encode("utf-8"))
    pretty_all(container)
    container.commit(outpath="./outputs/TestFixedBook.epub")


book_path_arg = Path(sys.argv[1]).expanduser().resolve()

if not book_path_arg.is_file():
    print(f"Error: File not found: {book_path_arg}")


BookProcess(book_path_arg)
