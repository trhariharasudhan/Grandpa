"""text_to_speech writes audio where it is supposed to, or refuses.

Tier 2: bounded rather than prompted. Generating audio is frequent enough that
a confirmation per call would be unusable -- and an unusable gate gets disabled
or clicked through, which is worse than a bound that holds silently. So the
damage is contained by *where* rather than *whether*: ``output_dir`` may name
Grandpa's own audio directory or a temporary one, and anywhere else is refused
rather than obeyed.

It is reachable unprompted from a saved manifest, which is what makes the
bound matter: without it, a step could write a file of arbitrary bytes to any
path the manifest chose.
"""

from __future__ import annotations










