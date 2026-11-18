"""Sorts a resume's plain text into the About you answers, by its section headings. Rules only: nothing leaves the server."""
import re

HEADINGS = {
    "projects": ("projects", "project", "academic projects", "personal projects", "key projects"),
    "internships": ("experience", "work experience", "professional experience", "employment", "employment history",
                    "internships", "internship", "internship experience", "work history"),
    "achievements": ("achievements", "awards", "certifications", "certificates", "accomplishments", "publications",
                     "honors", "honours", "awards and achievements", "certifications and achievements"),
    "skills": ("skills", "technical skills", "key skills", "core skills", "skills and tools", "core competencies"),
}
# Sections we don't copy. They are listed so that they end the section above them.
OTHER = ("education", "summary", "professional summary", "profile", "objective", "career objective", "contact",
         "languages", "hobbies", "interests", "references", "declaration", "personal details", "extracurricular activities")


def _heading(line):
    """The field a heading line starts, "" for a section we skip, None for an ordinary line."""
    word = re.sub(r"\s+", " ", line.replace("&", " and ")).strip(" \t:-–—|•").lower()
    for field, names in HEADINGS.items():
        if word in names:
            return field
    return "" if word in OTHER else None


