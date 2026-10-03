"""Conservative label parsing; no entity matching or database dependencies."""

import re
from dataclasses import dataclass


def clean_text(value):
    """Only outer whitespace/empty strings are missing; literal NA/None survive."""
    if value is None:
        return None
    value = value.strip()
    return value if value else None


def parse_labels(raw):
    """The observed delimiter is comma+space, not commas/semicolons in general."""
    if clean_text(raw) is None:
        return []
    return list(dict.fromkeys(p.strip() for p in raw.split(', ') if p.strip()))


@dataclass(frozen=True)
class CompanyParse:
    companies: list
    reasons: list
    status: str | None = None


# Match entire fragments only: never absorb an arbitrary company containing 'Co'.
CORPORATE_SUFFIX = re.compile(
    r'(?:inc\.?|incorporated|ltd\.?|limited|llc\.?|l\.l\.c\.?|'
    r'co\.?|corp\.?|corporation|plc\.?|gmbh|s\.?a\.?|'
    r'pty\.? ltd\.?|pte\.? ltd\.?|co\.? ltd\.?)', re.IGNORECASE
)


def parse_companies(raw):
    """Classify boundaries as SAFE, HEURISTIC or AMBIGUOUS; never merge case.

    Normal comma-space lists and literal pipes/semicolons are SAFE. Deterministic
    suffix repairs or preservation of enclosed commas are HEURISTIC. Malformed
    boundaries or suspicious standalone fragments make the whole row AMBIGUOUS;
    its candidate labels are audit evidence only, not normalized identities.
    Empty fields have no status. The caller preserves the exact source string.
    """
    if clean_text(raw) is None:
        return CompanyParse([], [])
    repairs, ambiguous = set(), set()
    parts, current, stack = [], [], []
    quoted = False
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == '"':
            quoted = not quoted
        elif not quoted and ch in '([{':
            stack.append(ch)
        elif not quoted and ch in ')]}':
            expected = {')': '(', ']': '[', '}': '{'}[ch]
            if stack and stack[-1] == expected:
                stack.pop()
            else:
                ambiguous.add('unbalanced_brackets')
        if raw[i:i+2] == ', ' and not quoted and not stack:
            parts.append(''.join(current).strip())
            current = []
            i += 2
            continue
        if ch == ',' and (quoted or stack):
            repairs.add('comma_inside_grouped_name')
        elif ch == ',' and raw[i:i+2] != ', ':
            ambiguous.add('unresolved_comma_without_space')
        current.append(ch)
        i += 1
    parts.append(''.join(current).strip())
    if quoted:
        ambiguous.add('unbalanced_quotes')
    if stack:
        ambiguous.add('unbalanced_brackets')
    result = []
    previous_suffix = None
    for part in parts:
        if not part:
            ambiguous.add('empty_company_fragment')
            previous_suffix = None
        elif CORPORATE_SUFFIX.fullmatch(part):
            suffix = re.sub(r'[^a-z]', '', part.lower())
            if result and not CORPORATE_SUFFIX.fullmatch(result[-1]):
                # Co., Ltd. is a recognized compound suffix. Other successive
                # legal suffixes (e.g. Inc., LLC) cannot safely be reconstructed.
                if previous_suffix and (previous_suffix, suffix) not in {
                        ('co', 'ltd'), ('co', 'limited')}:
                    ambiguous.add('uncertain_suffix_chain')
                result[-1] += ', ' + part
                repairs.add('corporate_suffix_reattached')
            else:
                result.append(part)
                ambiguous.add('orphan_corporate_suffix')
            previous_suffix = suffix
        else:
            result.append(part)
            previous_suffix = None
            if not any(ch.isalnum() for ch in part) or part.casefold() in {'and', 'or'}:
                ambiguous.add('suspicious_standalone_fragment')
    if raw.rstrip().endswith(','):
        ambiguous.add('trailing_comma')
    if len(result) != len(set(result)):
        repairs.add('repeated_company_label_removed')
    status = 'AMBIGUOUS' if ambiguous else 'HEURISTIC' if repairs else 'SAFE'
    reasons = sorted(ambiguous | repairs)
    if not reasons:
        reasons = ['normal_comma_space_list' if len(parts) > 1 else 'single_company_name']
    return CompanyParse(list(dict.fromkeys(result)), reasons, status)
