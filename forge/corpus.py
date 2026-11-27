"""Load portable source files and retrieve bounded, citable text."""

import csv
import hashlib
import io
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from forge.schemas import Chunking, Fact, Retrieval, Source

SUPPORTED = {".pdf", ".csv", ".md", ".txt", ".markdown"}
MAX_FILES = 40
MAX_BYTES = 20_000_000
MAX_WORDS = 45_000
STOP = set(
    """a an and are as at be been but by can could did do does for from had has have how
    i if in into is it its may might must of on or our please shall should so than that
    the their them then there these they this those to upon us use was we were what
    when where which who will with would you your tell explain clarify describe
    specified information details apply under about need according answer
    policy document records record requirements provide cover relevant rules guidance""".split()
)


def clean(value: str) -> str:
    return " ".join(value.split())


def normalized(value: str) -> str:
    return clean(value).casefold().replace("’", "'").replace("–", "-").replace("‑", "-")


def terms(value: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", normalized(value))
    return [
        word[:-3] + "y" if len(word) > 5 and word.endswith("ies")
        else word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss")
        else word
        for word in words
        if word not in STOP and (len(word) >= 2 or word.isnumeric())
    ]


@dataclass
class Corpus:
    sections: list[Source]
    digest: str
    warnings: list[str]

    @property
    def names(self) -> list[str]:
        return list(dict.fromkeys(section.name for section in self.sections))

    def chunks(self, config: Chunking) -> list[Source]:
        chunks = []
        for source in self.sections:
            words = source.text.split()
            step = config.size_words - config.overlap_words
            for number, start in enumerate(range(0, len(words), step), 1):
                end = start + config.size_words
                chunks.append(source.model_copy(update={
                    "id": f"{source.id}.{number}", "text": " ".join(words[start:end])
                }))
                if end >= len(words):
                    break
        return chunks


def text_sections(content: str) -> list[tuple[str, str]]:
    sections = []
    heading = "Text"
    for block in re.split(r"\n\s*\n", content):
        lines = block.strip().splitlines()
        if lines and lines[0].lstrip().startswith("#"):
            heading = lines.pop(0).strip().lstrip("#").strip() or heading
        value = clean(" ".join(lines))
        if value:
            sections.append((f"{heading} · §{len(sections) + 1}", value))
    return sections


def csv_sections(content: str) -> list[tuple[str, str]]:
    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames or not any(reader.fieldnames):
        raise ValueError("CSV header is empty")
    sections = []
    for row in reader:
        value = " · ".join(
            f"{clean(key)}: {clean(cell)}" for key, cell in row.items()
            if key and isinstance(cell, str) and cell.strip()
        )
        if value:
            sections.append((f"Row {reader.line_num}", value))
    return sections


def read_corpus(folder: Path) -> Corpus:
    if not folder.is_dir():
        raise ValueError(f"Document folder does not exist: {folder}")
    files, ignored = [], []
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.is_symlink() or any(
            part.startswith(".") for part in path.relative_to(folder).parts
        ):
            continue
        if path.suffix.lower() in SUPPORTED:
            files.append(path)
        else:
            ignored.append(path.relative_to(folder).as_posix())
    if len(files) > MAX_FILES:
        raise ValueError(f"Use at most {MAX_FILES} supported files per run.")
    if sum(path.stat().st_size for path in files) > MAX_BYTES:
        raise ValueError("The document set exceeds 20 MB.")
    digest = hashlib.sha256()
    sections = []
    warnings = [f"Unsupported file skipped: {name}" for name in ignored]
    for file_number, path in enumerate(files, 1):
        name = path.relative_to(folder).as_posix()
        data = path.read_bytes()
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
        try:
            if path.suffix.lower() == ".pdf":
                pdf = PdfReader(io.BytesIO(data))
                values = []
                for page_number, page in enumerate(pdf.pages, 1):
                    raw = page.extract_text(extraction_mode="layout") or page.extract_text() or ""
                    for block_number, block in enumerate(re.split(r"\n\s*\n", raw), 1):
                        if clean(block):
                            values.append((f"Page {page_number} · §{block_number}", clean(block)))
            else:
                content = data.decode("utf-8-sig")
                values = csv_sections(content) if path.suffix.lower() == ".csv" else text_sections(content)
        except Exception:
            warnings.append(f"Could not read {name}. Supply a text-based, unencrypted file.")
            continue
        if not values:
            warnings.append(f"No extractable text in {name}. Image-only PDFs need OCR before upload.")
        sections.extend(Source(id=f"D{file_number:02}-S{index:03}", name=name, locator=locator, text=value)
                        for index, (locator, value) in enumerate(values, 1))
    if not sections:
        raise ValueError("No readable text found. Supply a text PDF, CSV, Markdown or UTF-8 TXT file.")
    if sum(len(section.text.split()) for section in sections) > MAX_WORDS:
        raise ValueError("The extracted corpus exceeds 45,000 words. Split it into focused collections.")
    return Corpus(sections, digest.hexdigest(), warnings)


class Index:
    def __init__(self, chunks: list[Source]):
        self.chunks = chunks
        self.vectors = [Counter(terms(chunk.text)) for chunk in chunks]
        self.titles = [set(terms(Path(chunk.name).stem)) for chunk in chunks]
        frequencies = Counter(term for vector in self.vectors for term in vector)
        self.idf = {
            term: math.log(1 + (len(chunks) - count + 0.5) / (count + 0.5))
            for term, count in frequencies.items()
        }
        self.lengths = [sum(vector.values()) for vector in self.vectors]
        self.avg_length = sum(self.lengths) / max(len(chunks), 1)

    def search(self, query: str, options: Retrieval, *, restrict_named: bool = False) -> list[Source]:
        mentioned = {chunk.name for chunk in self.chunks if chunk.name.casefold() in query.casefold()}
        text = query
        for name in sorted(mentioned):
            text = re.sub(re.escape(name), " ", text, flags=re.I)
        keys = set(terms(text))
        ranked = []
        for chunk, vector, title, length in zip(self.chunks, self.vectors, self.titles, self.lengths):
            if restrict_named and mentioned and chunk.name not in mentioned:
                continue
            scale = 0.3 + 0.7 * length / max(self.avg_length, 1)
            score = sum(
                self.idf[term] * vector[term] * 2.2 / (vector[term] + 1.2 * scale)
                for term in sorted(keys & vector.keys())
            ) + 0.07 * len(keys & title)
            if len(chunk.text.split()) < 6:
                score *= 0.19
            if score > 0 and chunk.name in mentioned:
                score *= 1.3
            if score > 0:
                ranked.append((score, chunk))
        ranked.sort(key=lambda row: (-row[0], row[1].id))
        if options.diversify and ranked:
            best = ranked[0][0]
            names = set()
            first, rest = [], []
            for row in ranked:
                _, chunk = row
                if chunk.name not in names and row[0] >= best * 0.20:
                    first.append(row)
                    names.add(chunk.name)
                else:
                    rest.append(row)
            ranked = first + rest
        selected = []
        counts = Counter()
        for _, chunk in ranked:
            if counts[chunk.name] < options.per_source_limit:
                counts[chunk.name] += 1
                selected.append(chunk)
            if len(selected) == options.top_k:
                break
        return selected


def facts_from(source: Source) -> list[Fact]:
    if source.locator.startswith("Row "):
        units = [" · ".join(source.text.split(" · ")[:4])]
    else:
        units = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", source.text)
    result = []
    for unit in units:
        words = unit.split()
        if len(words) < 6:
            continue
        for start in range(0, len(words), 32):
            excerpt = " ".join(words[start:start + 36])
            if len(terms(excerpt)) >= 3:
                result.append(Fact(document=source.name, locator=source.locator, quote=excerpt))
    return result


def matches(fact: Fact, chunks: list[Source]) -> bool:
    return any(
        source.name == fact.document and source.locator == fact.locator
        and normalized(fact.quote) in normalized(source.text)
        for source in chunks
    )
