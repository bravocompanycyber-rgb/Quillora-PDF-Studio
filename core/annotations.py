import fitz

def add_highlight(source, output, page_number, rect):
    with fitz.open(str(source)) as document:

        page = document[page_number]

        annotation = page.add_highlight_annot(
            fitz.Rect(*rect)
        )

        annotation.update()
        document.save(str(output), garbage=3, deflate=True)

def add_note(source, output, page_number, position, text):
    with fitz.open(str(source)) as document:

        page = document[page_number]

        annotation = page.add_text_annot(
            fitz.Point(*position),
            text
        )

        annotation.update()
        document.save(str(output), garbage=3, deflate=True)