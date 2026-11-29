from texmine.document import load, prose_with_placeholders, render_placeholders, sentences

MD = r"""---
title: Sample
---

# Top

Let $`x`$ be a point and $y$ a value. It costs $5 and $10 to buy.
Escaped \$z\$ is not math; neither is `$code$` nor <span title="$attr$">ok</span>.

## Part

$$
E = mc^2
$$

```python
x = "$not math$"
```

```math
\sum_i x_i
```

Inline \(a+b\) and display \[c\] and <!-- $hidden$ --> done.
<script>var s = "$no$";</script>
"""


def test_spans_found():
    doc = load("t.md", MD)
    got = [(s.delim, s.tex.strip()) for s in doc.spans]
    assert got == [
        ("gitlab", "x"),
        ("dollar", "y"),
        ("dollars", "E = mc^2"),
        ("mathfence", r"\sum_i x_i"),
        ("paren", "a+b"),
        ("bracket", "c"),
    ]
    assert doc.title == "Sample"


def test_sections_and_blocks():
    doc = load("t.md", MD)
    titles = [s.title for s in doc.sections]
    assert titles == ["Sample", "Top", "Part"]
    by_tex = {s.tex.strip(): s for s in doc.spans}
    assert doc.sections[by_tex["x"].section].title == "Top"
    assert doc.sections[by_tex["E = mc^2"].section].path == ["Top", "Part"]
    assert by_tex["x"].block == by_tex["y"].block


def test_offsets_exact():
    doc = load("t.md", MD)
    for s in doc.spans:
        assert MD[s.tex_start:s.tex_end] == s.tex


def test_prose_and_sentences():
    doc = load("t.md", MD)
    sp = doc.spans[0]
    text, mapping = prose_with_placeholders(doc, sp.block)
    assert "⟦s1⟧" in text
    sents = sentences(render_placeholders(text, mapping))
    assert sents[0].startswith("Let $x$ be a point")


def test_sentence_abbrev():
    assert len(sentences("See Fig. 3 for details. E. F. Moore proposed it. Done.")) == 3


def test_html_mode_entities():
    h = "<h2>Sec</h2><p>Let \\(a &lt; b\\) hold.</p><pre>\\(no\\)</pre>"
    doc = load("t.html", h)
    assert [s.tex for s in doc.spans] == ["a < b"]
    assert doc.spans[0].entity_encoded
