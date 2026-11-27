"""The public documents the chatbot answers from.

Each source declares its heading style, because the documents number their sections
differently and the chunker needs to know which pattern to look for.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class HeadingStyle(StrEnum):
    DECIMAL = "decimal"  # "8.", "8.1.", "8.3.1." (Examination Policies and Procedures)
    PART_SECTION = "part_section"  # "Part 5: ...", "Section 8." (Joint rules for registration)
    PARAGRAPH = "paragraph"  # "§ 12: Eksamensregler" (curriculum)
    MODULE = "module"  # one section per course module (module descriptions)


@dataclass(frozen=True)
class Source:
    doc_id: str
    title: str
    url: str
    filename: str
    language: Literal["da", "en"]
    heading_style: HeadingStyle

    @property
    def kind(self) -> Literal["pdf", "html"]:
        return "html" if self.filename.endswith(".html") else "pdf"


SOURCES: tuple[Source, ...] = (
    Source(
        doc_id="exam-policies-2023",
        title="Examination Policies and Procedures for Examinations at Aalborg University",
        url="https://www.aaudxp-cms.aau.dk/media/ay2frjck/en-eksamensordning-26-05-2023.pdf",
        filename="exam-policies-2023.pdf",
        language="en",
        heading_style=HeadingStyle.DECIMAL,
    ),
    Source(
        doc_id="registration-rules-2022",
        title="Joint rules for course and exam registration at Aalborg University",
        url="https://www.aaudxp-cms.aau.dk/media/0gdahqod/joint-rules-for-course-and-exam-registration-at-aalborg-university-13-september-2022.pdf",
        filename="registration-rules-2022.pdf",
        language="en",
        heading_style=HeadingStyle.PART_SECTION,
    ),
    Source(
        doc_id="curriculum-bsc-software-2025-cph",
        title="Studieordning for bacheloruddannelsen i software, 2025, København",
        url="https://studieordninger.aau.dk/2025/50/5902",
        filename="curriculum-bsc-software-2025-cph.html",
        language="da",
        heading_style=HeadingStyle.PARAGRAPH,
    ),
    Source(
        doc_id="modules-bsc-software-2025-cph",
        title="Moduler, bacheloruddannelsen i software, 2025, København",
        url="https://studieordninger.aau.dk/2025/50/5902/pdfcourses",
        filename="modules-bsc-software-2025-cph.pdf",
        language="da",
        heading_style=HeadingStyle.MODULE,
    ),
)
