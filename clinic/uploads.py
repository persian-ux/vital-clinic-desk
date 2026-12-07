"""Bounded uploads, canonical image encoding, and conservative PDF validation."""
import io
from pathlib import Path
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.files.uploadhandler import FileUploadHandler, StopUpload


class BoundedUploadHandler(FileUploadHandler):
    def __init__(self, request=None):
        super().__init__(request)
        self.total = 0

    def receive_data_chunk(self, raw_data, start):
        self.total += len(raw_data)
        if self.total > 5 * 1024 * 1024:
            raise StopUpload(connection_reset=False)
        return raw_data

    def file_complete(self, file_size):
        return None


def validate_attachment(f):
    if not f.size or f.size > 5 * 1024 * 1024:
        raise ValidationError("Upload a nonempty file of at most 5 MB.")
    name = f.name
    if any(ord(c) < 32 for c in name) or any(c in name for c in (":", "\\", "/")):
        raise ValidationError("Choose a simple filename without path characters.")
    suffix = Path(name).suffix.lower()
    if suffix not in (".pdf", ".png", ".jpg", ".jpeg"):
        raise ValidationError("Upload a PDF, PNG or JPEG file.")
    if any(part.lower() in ("exe", "html", "htm", "svg", "js", "php", "sh", "bat", "cmd") for part in name.split(".")[:-1]):
        raise ValidationError("Executable filename extensions are not allowed.")
    raw = f.read(5 * 1024 * 1024 + 1)
    f.seek(0)
    if suffix == ".pdf":
        from pypdf import PdfReader
        from pypdf.generic import DictionaryObject, ArrayObject, IndirectObject
        forbidden = {"/OpenAction", "/AA", "/JS", "/JavaScript", "/Launch", "/EmbeddedFiles", "/EmbeddedFile", "/RichMedia", "/XFA", "/AcroForm"}
        try:
            if not raw.startswith(b"%PDF-") or not raw.rstrip().endswith(b"%%EOF"):
                raise ValueError()
            reader = PdfReader(io.BytesIO(raw), strict=True)
            if reader.is_encrypted or not 1 <= len(reader.pages) <= 100:
                raise ValueError()
            seen, count = set(), [0]
            def inspect(obj, depth=0):
                count[0] += 1
                if count[0] > 20000 or depth > 40:
                    raise ValueError()
                if isinstance(obj, IndirectObject):
                    key = (obj.idnum, obj.generation)
                    if key in seen:
                        return
                    seen.add(key)
                    obj = obj.get_object()
                if isinstance(obj, DictionaryObject):
                    if forbidden.intersection(map(str, obj.keys())) or str(obj.get("/S", "")) in forbidden:
                        raise ValueError()
                    for value in obj.values():
                        inspect(value, depth+1)
                elif isinstance(obj, ArrayObject):
                    for value in obj:
                        inspect(value, depth+1)
            inspect(reader.trailer)
        except Exception:
            raise ValidationError("Use a valid, unencrypted PDF with up to 100 pages and no active content, forms or embedded files.")
        return SimpleUploadedFile(name, raw, content_type="application/pdf")
    try:
        import warnings
        from PIL import Image
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            original = Image.open(io.BytesIO(raw))
            expected = "PNG" if suffix == ".png" else "JPEG"
            if original.format != expected or original.width * original.height > 20000000:
                raise ValueError()
            original.verify()
            original = Image.open(io.BytesIO(raw))
            original.load()
            clean = original.convert("RGBA" if expected == "PNG" else "RGB")
            output = io.BytesIO()
            clean.save(output, format=expected)
            if output.tell() > 5 * 1024 * 1024:
                raise ValueError()
        return SimpleUploadedFile(name, output.getvalue(), content_type="image/png" if expected == "PNG" else "image/jpeg")
    except Exception:
        raise ValidationError("Invalid image. Use a matching PNG/JPEG extension, at most 20 megapixels and 5 MB.")
