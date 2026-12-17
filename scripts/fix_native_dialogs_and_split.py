#!/usr/bin/env python3
"""Force Windows Explorer dialogs + page-grid split/delete in main_window.py."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / "ui" / "main_window.py"
text = path.read_text(encoding="utf-8")
original = text

native_block = '''
    def _start_dir(self) -> str:
        try:
            from core.app_settings import load_settings
            s = load_settings()
            for key in ("last_folder", "start_folder"):
                folder = (s.get(key) or "").strip()
                if folder and Path(folder).is_dir():
                    return folder
        except Exception:
            pass
        docs = Path.home() / "Documents"
        return str(docs if docs.is_dir() else Path.home())

    def _remember_folder(self, path):
        if not path:
            return
        try:
            from core.app_settings import set_value
            p = Path(path)
            folder = str(p.parent if p.suffix else p)
            if Path(folder).is_dir():
                set_value("last_folder", folder)
        except Exception:
            pass

    def choose_pdf(self, title="Select PDF"):
        from ui.native_dialogs import open_file
        path = open_file(self, title, self._start_dir(), "PDF files (*.pdf);;All files (*.*)")
        self._remember_folder(path)
        return path

    def choose_pdfs(self, title="Select PDF files"):
        from ui.native_dialogs import open_files
        paths = open_files(self, title, self._start_dir(), "PDF files (*.pdf);;All files (*.*)")
        if paths:
            self._remember_folder(paths[0])
        return paths

    def save_pdf(self, title="Save PDF"):
        from ui.native_dialogs import save_file
        path = save_file(self, title, self._start_dir(), "PDF files (*.pdf);;All files (*.*)")
        if path and not path.lower().endswith(".pdf"):
            path += ".pdf"
        self._remember_folder(path)
        return path

    def choose_folder(self, title="Choose output folder"):
        from ui.native_dialogs import choose_folder
        safe_title = title.replace("directory", "folder").replace("Directory", "Folder")
        path = choose_folder(self, safe_title, self._start_dir())
        self._remember_folder(path)
        return path

'''

if "from ui.native_dialogs import open_file" not in text:
    start = text.find("    def choose_pdf(self")
    if start < 0:
        start = text.find("    def open_pdf(self")
        text = text[:start] + native_block + text[start:]
    else:
        end = text.find("    def require_pdf", start)
        if end < 0:
            end = text.find("    def open_pdf", start)
        text = text[:start] + native_block + text[end:]

if "def require_pdf" not in text:
    text = text.replace(
        "    def open_pdf(self",
        '''    def require_pdf(self, title="Select PDF"):
        if self.current_pdf and Path(self.current_pdf).is_file():
            return str(self.current_pdf)
        path = self.choose_pdf(title)
        if path:
            self.open_pdf(path)
        return path or None

    def open_pdf(self''',
        1,
    )

if "Choose pages to extract" not in text:
    start = text.find("    def split_pdf(self):")
    if start >= 0:
        end = text.find("\n    def ", start + 10)
        text = text[:start] + '''    def split_pdf(self):
        source = self.require_pdf("Select PDF to split")
        if not source:
            return
        from ui.page_picker import PagePickerDialog
        dialog = PagePickerDialog(source, self, title="Choose pages to extract / split", mode="keep")
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        pages = dialog.selected_pages_1based()
        if not pages:
            QMessageBox.warning(self, "No pages selected", "Select at least one page.")
            return
        folder = self.choose_folder("Choose folder for split pages")
        if not folder:
            return
        def work():
            from core.advanced_pdf import AdvancedPDF
            from pathlib import Path as P
            out_dir = P(folder)
            written = []
            for page in pages:
                target = out_dir / f"{P(source).stem}_page_{page}.pdf"
                AdvancedPDF.extract_pages(source, target, [page - 1])
                written.append(str(target))
            return f"{len(written)} file(s) saved in {folder}"
        self.run_job(work, lambda msg: self.done("Split complete", msg), "Splitting selected pages")
''' + text[end:]

if "Choose pages to delete" not in text:
    start = text.find("    def delete_selected_pages(self):")
    if start >= 0:
        end = text.find("\n    def ", start + 10)
        text = text[:start] + '''    def delete_selected_pages(self):
        source = self.require_pdf("Select PDF")
        if not source:
            return
        from ui.page_picker import PagePickerDialog
        dialog = PagePickerDialog(source, self, title="Choose pages to delete", mode="drop")
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        pages = dialog.selected_pages_1based()
        if not pages:
            QMessageBox.warning(self, "No pages selected", "Select at least one page to remove.")
            return
        output = self.save_pdf("Save PDF without deleted pages")
        if not output:
            return
        self.run_job(
            lambda: PDFEngine.delete_pages(source, output, pages),
            lambda result: self.done(f"Removed {len(pages)} page(s)", result),
            "Removing selected pages",
        )
''' + text[end:]

text = text.replace(
    'QFileDialog.getOpenFileNames(self, "Select PDFs to merge", "", "PDF (*.pdf)")[0]',
    'self.choose_pdfs("Select PDFs to merge")',
)
text = text.replace(
    'QFileDialog.getOpenFileNames(self, "Select PDFs", "", "PDF (*.pdf)")[0]',
    'self.choose_pdfs("Select PDFs")',
)

if text == original:
    print("Already applied.")
else:
    path.write_text(text, encoding="utf-8")
    print(f"Updated {path}")
