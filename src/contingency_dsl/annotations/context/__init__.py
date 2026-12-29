"""context-ext: the environmental context a phase or schedule is run in.

Adds the @context annotation, used in renewal (ABA/ABC/AAB) designs.

References:
    Bouton, M. E. (2002). Context, ambiguity, and unlearning: Sources of
        relapse after behavioral extinction. Biological Psychiatry, 52(10),
        976-986. https://doi.org/10.1016/S0006-3223(02)01546-9
"""

from .extension import ContextExtension
from .types import ContextAnnotation

__all__ = ["ContextAnnotation", "ContextExtension"]
