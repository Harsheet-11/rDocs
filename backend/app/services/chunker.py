import re
import logging
from typing import List, Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MIN_CHUNK_CHARS = 2
MAX_CHUNK_CHARS = 80
OVERLAP_LINES = 3

SECTION_HEADER_PATTERNS = [
    r'^abstract$',
    r'^(1|2|3|4|5|6|7|8|9|10)\.\s+\w+',
    r'^(i|ii|iii|iv|v|vi)\.\s+\w+',
    r'^introduction$',
    r'^(related work|background)$',
    r'^(method|methodology|methods|approach)s?$',
    r'^(experiment|experiments|experimental( setup)?)$',
    r'^(result|results)$',
    r'^(evaluation|evaluations)$',
    r'^(discussion)$',
    r'^(conclusion|conclusions)$',
    r'^(references|bibliography)$',
    r'^(appendix|appendices)$',
    r'^acknowledgements?$',
    r'^(limitations?)$',
    r'^(future work)$',
]

COMPILED_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in SECTION_HEADER_PATTERNS
]


def is_section_header(text: str) -> bool:

    text = text.strip()  # remove spaces

    if len(text) > 80:   # too long -> probably normal sentence
        return False

    if len(text) < 2:    # too short
        return False

    # CHECK: 1 check known section names
    #  Does it match "Abstract", "Introduction", etc
    for pattern in COMPILED_PATTERNS:
        if pattern.match(text):
            return True

    # CHECK: 2 check numbered sections like 2.1 Dataset
    # Does it look like "2.1 Something"
    if re.match(r'^\d+(\.\d+)*\s+[A-Z]', text):
        return True

    # CHECK: 3 check ALL CAPS headers
    # Is it ALLCAPS like "RESULTS"
    if text.isupper() and 3 < len(text) < 30:
        return True

    return False


def lines_to_text(lines: List[Dict]) -> str:

    # combine line texts into one string
    return " ".join(
        line["text"]
        for line in lines
        if line["text"].strip()
    )


def lines_to_tagged_text(lines: List[Dict]) -> str:

    parts = []

    for line in lines:

        if line["text"].strip():

            # add location tags
            parts.append(
                f"[P{line['page']} L{line['line_on_page']}] {line['text']}"
            )

    return "\n".join(parts)

# MAIN CHUNKING FUNCTION
def detect_sections(lines: List[Dict]) -> List[Dict[str, Any]]:

    sections = []

    current_section_name = "preamble"
    current_section_start = 0
    current_section_lines = []

    #  detects new sections when a HEADER is found
    for i, line in enumerate(lines):

        text = line["text"].strip()

        # new section found
        if is_section_header(text) and i > 0:

            # save previous section
            if current_section_lines:

                sections.append({
                    "name": current_section_name,
                    "lines": current_section_lines,
                    "start": current_section_start,
                    "end": i - 1
                })

            # start new section
            current_section_name = text
            current_section_start = i
            current_section_lines = [line]

        else:
            # continue current section
            current_section_lines.append(line)

    # save final section
    if current_section_lines:

        sections.append({
            "name": current_section_name,
            "lines": current_section_lines,
            "start": current_section_start,
            "end": len(lines) - 1
        })

    logger.info(f"Detected {len(sections)} sections")

    return sections


def split_section_into_chunks(
    section_name: str,
    section_lines: List[Dict],
    paper_id: int,
    chunk_counter: List[int]
) -> List[Dict[str, Any]]:

    chunks = []

    current_lines = []
    current_chars = 0

    for line in section_lines:

        line_text = line["text"].strip()
        line_chars = len(line_text)

        # if adding line exceeds max chunk size
        if current_chars + line_chars > MAX_CHUNK_CHARS and current_lines:

            # save chunk only if large enough
            if current_chars >= MIN_CHUNK_CHARS:

                chunk = build_chunk(
                    lines=current_lines,
                    paper_id=paper_id,
                    section=section_name,
                    chunk_index=chunk_counter[0]
                )

                chunks.append(chunk)

                chunk_counter[0] += 1

                # overlap last lines into next chunk
                overlap_lines = (
                    current_lines[-OVERLAP_LINES:]
                    if len(current_lines) > OVERLAP_LINES
                    else current_lines[:]
                )

                current_lines = overlap_lines + [line]

                # recalculate size
                current_chars = sum(
                    len(l["text"])
                    for l in current_lines
                )

            else:
                # chunk too small -> continue adding
                current_lines.append(line)
                current_chars += line_chars

        else:
            # keep adding lines
            current_lines.append(line)
            current_chars += line_chars

    # save final chunk
    if current_lines and current_chars >= MIN_CHUNK_CHARS:

        chunk = build_chunk(
            lines=current_lines,
            paper_id=paper_id,
            section=section_name,
            chunk_index=chunk_counter[0]
        )

        chunks.append(chunk)

        chunk_counter[0] += 1

    return chunks


def build_chunk(
    lines: List[Dict],
    paper_id: int,
    section: str,
    chunk_index: int
) -> Dict[str, Any]:

    if not lines:
        return {}

    first_line = lines[0]
    last_line = lines[-1]

    plain_text = lines_to_text(lines)

    tagged_text = lines_to_tagged_text(lines)

    return {

        "chunk_id": f"paper_{paper_id}_chunk_{chunk_index}",

        "paper_id": paper_id,

        "text": plain_text,

        "tagged_text": tagged_text,

        "section": section,

        "page_start": first_line["page"],

        "page_end": last_line["page"],

        "line_start": first_line["global_line"],

        "line_end": last_line["global_line"],

        "line_on_page_start": first_line["line_on_page"],

        "char_count": len(plain_text)
    }


def chunk_paper(
    paper_id: int,
    lines: List[Dict]
) -> List[Dict[str, Any]]:

    logger.info(
        f"Chunking paper {paper_id}: {len(lines)} lines"
    )

    if not lines:
        return []

    # detect sections
    sections = detect_sections(lines)

    all_chunks = []

    # mutable counter
    chunk_counter = [0]

    # process each section
    for section in sections:

        section_chunks = split_section_into_chunks(
            section_name=section["name"],
            section_lines=section["lines"],
            paper_id=paper_id,
            chunk_counter=chunk_counter
        )

        all_chunks.extend(section_chunks)

    logger.info(
        f"Chunking complete: "
        f"{len(all_chunks)} chunks "
        f"from {len(sections)} sections"
    )

    # chunk statistics
    if all_chunks:

        sizes = [
            c["char_count"]
            for c in all_chunks
        ]

        avg = sum(sizes) // len(sizes)

        logger.info(
            f"Chunk sizes: "
            f"avg={avg}, "
            f"min={min(sizes)}, "
            f"max={max(sizes)}"
        )

    return all_chunks