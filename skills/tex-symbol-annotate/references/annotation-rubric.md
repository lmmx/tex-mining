# Annotation Quality Rubric

## Core Rule: Ground Every Gloss in the Document

Never invent notation meanings from general mathematical folklore when the
document defines a specific convention. If a text uses $S$ for a finite state
alphabet rather than entropy, annotate **what this document means by $S$**.

If the text uses a symbol without explicitly defining it (e.g., standard
background notation like $\mathbb{R}$ or $\nabla$), say so briefly and tie it
to its role in the document.

## Anti-Patterns to Avoid

1. **Circular / tautological glosses**
   - Bad: `short_gloss: "The variable x."`
   - Good: `short_gloss: "Continuous state coordinate of the system at time t."`
2. **Bloated tooltips**
   - Keep `short_gloss` to **1 crisp sentence (8–220 chars)** — readable at a
     glance inside a hover popover.
   - Put broader cross-document motivation in `global_role` (1–2 sentences).
3. **Copy-pasting symbol glosses into expression summaries**
   - Bad: `"Equals alpha times x plus beta, where alpha is the slope..."`
   - Good: `"Linear predictor combining the scaled input feature with the bias offset."`
4. **Conflating overloaded symbols**
   - When `overloading_suspect` is true, inspect every section excerpt in the
     isolated packet. If the symbol shifts meaning, record `scope_overrides`
     rather than blending two incompatible definitions into one vague gloss.
5. **Annotating bound dummy indices as global concepts**
   - Bound indices (`i` in `\sum_{i=1}^n`) are skipped by default. Only
     annotate them if the author assigns them a fixed structural meaning across
     the paper (e.g., `i` always indexes agents while `t` always indexes time).

## Field Checklist

- `short_gloss`: Immediate memory jog (noun phrase for symbols; active verb phrase for equations).
- `global_role`: Why this symbol or equation matters across the document's argument.
- `domain_or_type`: Concise mathematical type (`finite set`, `stochastic matrix`, `probability measure`, `binary relation`).
- `sub_span_glosses`: Only gloss sub-spans that clarify structure (LHS vs. RHS, nontrivial numerator/denominator, summation body). Skip trivial single-symbol sub-spans.
