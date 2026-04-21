#!/usr/bin/env python3
"""Verify that content outside FEEDBACK zones is preserved verbatim."""
import re
import sys
import difflib

FEEDBACK_RE = re.compile(
    r'<!--\s*FEEDBACK\b.*?<!--\s*/FEEDBACK\s*-->',
    flags=re.DOTALL
)
LOG_RE = re.compile(
    r'<!--\s*REFINEMENT_LOG\b.*?-->',
    flags=re.DOTALL
)

def normalize(text):
    # Strip trailing whitespace per line; collapse runs of blank lines
    text = '\n'.join(line.rstrip() for line in text.splitlines())
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def strip_feedback(text):
    return FEEDBACK_RE.sub('', text)

def strip_log(text):
    return LOG_RE.sub('', text)

def verify(input_path, output_path):
    with open(input_path) as f:
        input_text = f.read()
    with open(output_path) as f:
        output_text = f.read()

    input_protected = normalize(strip_log(strip_feedback(input_text)))
    output_nonfeedback = normalize(strip_log(strip_feedback(output_text)))

    input_lines = input_protected.splitlines()
    output_lines = output_nonfeedback.splitlines()

    matcher = difflib.SequenceMatcher(None, input_lines, output_lines)
    violations = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ('delete', 'replace'):
            for line in input_lines[i1:i2]:
                if line.strip():
                    violations.append(('missing', line))
            if tag == 'replace':
                for line in output_lines[j1:j2]:
                    if line.strip():
                        violations.append(('substituted', line))

    if not violations:
        print("PASS: all protected content preserved")
        return 0

    print(f"FAIL: {len(violations)} protected-content violations")
    for kind, line in violations[:30]:
        print(f"  [{kind}] {line[:120]}")
    if len(violations) > 30:
        print(f"  ... and {len(violations) - 30} more")
    return 1

if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} <input.md> <output.md>")
        sys.exit(2)
    sys.exit(verify(sys.argv[1], sys.argv[2]))
